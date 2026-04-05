# Tier 3: MCP Server + REST API + Agent Integration — Detailed Implementation

## Context

- **Prerequisite**: Tier 1 and Tier 2 must be completed first
- **Goal**: Build MCP server + improve REST API + create agent workflow so coding agents can automatically search and save prompts

---

## Step 1: Install MCP SDK

### File: `requirements.txt`

Add:
```
mcp>=1.0.0
```

### File: `pyproject.toml`

Add to dependencies:
```toml
"mcp>=1.0.0",
```

Install: `.venv\Scripts\pip.exe install mcp`

---

## Step 2: Create MCP Server

### File: `prompt_lib/mcp_server.py` [NEW FILE]

This is the complete MCP server that exposes 5 tools. It reuses the existing agent classes (Analyzer, Searcher, Refiner, FeedbackAgent) and the SQLAlchemy-based repository.

```python
"""
MCP (Model Context Protocol) Server for prompt-lib.

Exposes the prompt library as tools that coding agents
(Copilot, Antigravity, etc.) can call directly.

Run with: python -m prompt_lib.mcp_server
"""
import logging
from mcp.server.fastmcp import FastMCP

from prompt_lib.db.database import init_db, get_db
from prompt_lib.db.repository import PromptRepository
from prompt_lib.embeddings.engine import get_embedding
from prompt_lib.agents.analyzer import RequirementAnalyzer
from prompt_lib.agents.searcher import PromptSearcher
from prompt_lib.agents.refiner import PromptRefiner
from prompt_lib.agents.feedback import FeedbackAgent

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

# Initialize MCP server
mcp = FastMCP(
    "prompt-lib",
    description="Self-improving prompt library for coding agents. "
                "Search, generate, and save reusable prompt templates."
)


def _get_services():
    """Create fresh DB session and service instances."""
    db = get_db()
    repo = PromptRepository(db)
    analyzer = RequirementAnalyzer()
    searcher = PromptSearcher(repo)
    refiner = PromptRefiner()
    feedback = FeedbackAgent()
    return db, repo, analyzer, searcher, refiner, feedback


@mcp.tool()
def search_prompts(query: str, limit: int = 5) -> str:
    """
    Search the prompt library using semantic search.

    Args:
        query: Natural language description of what you need
              (e.g. "login page with OAuth", "REST API with pagination")
        limit: Maximum number of results to return (default: 5)

    Returns:
        A formatted list of matching prompts with scores, titles,
        domains, tags, and use cases.
    """
    db, repo, analyzer, searcher, _, _ = _get_services()
    try:
        structured = analyzer.analyze(query)
        results = searcher.search(structured, limit=limit)

        if not results:
            return "No matching prompts found. Try a different query."

        output_lines = [f"Found {len(results)} matching prompt(s):\n"]
        for i, result in enumerate(results, 1):
            p = result.prompt
            score_pct = int(result.score * 100)
            output_lines.append(
                f"{i}. **{p.title}** ({score_pct}% match)\n"
                f"   ID: {p.id}\n"
                f"   Domain: {p.domain} | Complexity: {p.complexity}\n"
                f"   Tags: {', '.join(p.tags)}\n"
                f"   Use case: {p.use_case}\n"
            )
        return "\n".join(output_lines)
    finally:
        db.close()


@mcp.tool()
def generate_prompt(requirement: str, refine: bool = True) -> str:
    """
    Generate a tailored prompt for a coding task.

    Analyzes the requirement, finds the best matching prompt
    in the library, and optionally refines it to match the
    specific requirement.

    Args:
        requirement: Natural language description of the feature to build
                    (e.g. "I need a data table with pagination and sorting in React")
        refine: Whether to refine the matched prompt for the specific requirement
               (default: True)

    Returns:
        The generated prompt text ready to use, along with match info.
    """
    db, repo, analyzer, searcher, refiner, _ = _get_services()
    try:
        # 1. Analyze the requirement
        structured = analyzer.analyze(requirement)

        # 2. Search for best match
        results = searcher.search(structured, limit=1)
        if not results:
            return (
                "No matching prompts found in the library. "
                "Try seeding the library first, or save a prompt manually."
            )

        best = results[0]

        # 3. Refine if requested
        if refine:
            final_prompt = refiner.refine(best.prompt, structured)
        else:
            final_prompt = best.prompt.prompt

        # 4. Log usage
        repo.log_usage(best.prompt.id, requirement)

        # 5. Return formatted result
        score_pct = int(best.score * 100)
        return (
            f"## Match: {best.prompt.title} ({score_pct}% match)\n"
            f"**Source ID**: {best.prompt.id} (v{best.prompt.version})\n"
            f"**Domain**: {structured.domain} | **Complexity**: {structured.complexity}\n\n"
            f"---\n\n"
            f"## Prompt\n\n"
            f"{final_prompt}\n\n"
            f"---\n\n"
            f"*After successfully implementing this feature, call "
            f"`save_successful_prompt` to store it back in the library.*"
        )
    finally:
        db.close()


@mcp.tool()
def save_successful_prompt(
    requirement: str,
    prompt_used: str,
    notes: str = ""
) -> str:
    """
    Save a successful prompt back to the library (feedback loop).

    Call this AFTER a feature has been successfully implemented
    using a prompt. The system will generalize the prompt into
    a reusable template and store it in the library.

    Args:
        requirement: The original requirement/task description
                    (e.g. "I needed a login page with OAuth support")
        prompt_used: The exact prompt text that was used to implement the feature
        notes: Optional implementation notes — any manual tweaks or
              constraints that were needed for success

    Returns:
        Confirmation with the saved prompt's title and ID.
    """
    db, repo, analyzer, _, _, feedback = _get_services()
    try:
        # 1. Analyze the original requirement
        structured = analyzer.analyze(requirement)

        # 2. Generalize into a reusable prompt template
        new_prompt = feedback.create_prompt_from_success(
            structured, prompt_used, notes
        )

        # 3. Generate embedding for semantic search
        emb = get_embedding(new_prompt.use_case)

        # 4. Save to database
        entry = repo.create(new_prompt, embedding=emb)

        return (
            f"✅ Prompt saved successfully!\n\n"
            f"**Title**: {entry.title}\n"
            f"**ID**: {entry.id}\n"
            f"**Domain**: {entry.domain}\n"
            f"**Tags**: {', '.join(entry.tags)}\n\n"
            f"The prompt has been generalized and stored in the library "
            f"for future use."
        )
    except Exception as e:
        logger.error(f"Failed to save prompt: {e}")
        return f"❌ Failed to save prompt: {str(e)}"
    finally:
        db.close()


@mcp.tool()
def list_prompts(domain: str = "", tag: str = "") -> str:
    """
    List all prompts in the library, optionally filtered.

    Args:
        domain: Filter by domain (e.g. "frontend", "backend", "auth",
               "database", "devops", "testing", "fullstack", "other").
               Leave empty for all domains.
        tag: Filter by tag (e.g. "react", "api", "jwt").
            Leave empty for all tags.

    Returns:
        A formatted table of all prompts with titles, domains, tags, and scores.
    """
    db, repo, _, _, _, _ = _get_services()
    try:
        prompts = repo.get_all(
            domain=domain if domain else None,
            tag=tag if tag else None
        )

        if not prompts:
            return "No prompts found. Try seeding the library first."

        output_lines = [f"Library contains {len(prompts)} prompt(s):\n"]
        for p in prompts:
            tags_str = ", ".join(p.tags[:4])
            if len(p.tags) > 4:
                tags_str += f" +{len(p.tags) - 4} more"
            score_str = f"{int(p.success_rate * 100)}%" if p.usage_count > 0 else "N/A"
            output_lines.append(
                f"- **{p.title}** [{p.domain}] ({p.complexity})\n"
                f"  ID: {p.id} | Tags: {tags_str} | "
                f"Usage: {p.usage_count} | Success: {score_str}"
            )
        return "\n".join(output_lines)
    finally:
        db.close()


@mcp.tool()
def get_prompt(prompt_id: str) -> str:
    """
    Get the full details of a specific prompt by ID.

    Args:
        prompt_id: The UUID of the prompt to retrieve

    Returns:
        Full prompt details including the prompt text, use case,
        tags, constraints, and usage statistics.
    """
    db, repo, _, _, _, _ = _get_services()
    try:
        entry = repo.get_by_id(prompt_id)
        if not entry:
            return f"No prompt found with ID: {prompt_id}"

        constraints_str = "\n".join(f"- {c}" for c in entry.constraints) if entry.constraints else "None"
        return (
            f"# {entry.title}\n\n"
            f"**ID**: {entry.id} (v{entry.version})\n"
            f"**Domain**: {entry.domain} | **Complexity**: {entry.complexity}\n"
            f"**Tags**: {', '.join(entry.tags)}\n"
            f"**Usage Count**: {entry.usage_count} | "
            f"**Success Rate**: {int(entry.success_rate * 100)}%\n\n"
            f"## Prompt\n\n{entry.prompt}\n\n"
            f"## Use Case\n\n{entry.use_case}\n\n"
            f"## Constraints\n\n{constraints_str}\n"
        )
    finally:
        db.close()


# Entry point
if __name__ == "__main__":
    init_db()
    mcp.run()
```

---

## Step 3: Create MCP Configuration File

### File: `.mcp.json` [NEW FILE] (project root)

This tells Copilot/Antigravity how to connect to the MCP server:

```json
{
  "mcpServers": {
    "prompt-lib": {
      "command": "python",
      "args": ["-m", "prompt_lib.mcp_server"],
      "cwd": ".",
      "env": {}
    }
  }
}
```

> **Note**: For VS Code Copilot, this file goes in the project root. For Antigravity, place it at `.gemini/settings.json` under the `mcpServers` key.

---

## Step 4: Improve REST API Endpoints

### File: `prompt_lib/app.py` — Add new API routes

Add these routes AFTER the existing `/api/save` endpoint:

```python
# --- NEW: REST API for programmatic access ---

@app.get("/api/prompts")
async def api_list_prompts(domain: str = None, tag: str = None):
    """List all prompts, optionally filtered by domain or tag."""
    db, repo, _, _, _, _ = get_services()
    try:
        prompts = repo.get_all(domain=domain, tag=tag)
        return {
            "status": "success",
            "count": len(prompts),
            "prompts": [p.model_dump(exclude={"embedding"}) for p in prompts]
        }
    finally:
        db.close()


@app.get("/api/prompts/{prompt_id}")
async def api_get_prompt(prompt_id: str):
    """Get a specific prompt by ID."""
    db, repo, _, _, _, _ = get_services()
    try:
        entry = repo.get_by_id(prompt_id)
        if not entry:
            return JSONResponse(
                status_code=404,
                content={"status": "error", "message": "Prompt not found"}
            )
        return {
            "status": "success",
            "prompt": entry.model_dump(exclude={"embedding"})
        }
    finally:
        db.close()


@app.delete("/api/prompts/{prompt_id}")
async def api_delete_prompt(prompt_id: str):
    """Delete a prompt by ID."""
    db, repo, _, _, _, _ = get_services()
    try:
        deleted = repo.delete(prompt_id)
        if not deleted:
            return JSONResponse(
                status_code=404,
                content={"status": "error", "message": "Prompt not found"}
            )
        return {"status": "success", "message": "Prompt deleted"}
    finally:
        db.close()


@app.get("/api/stats")
async def api_stats():
    """Get library statistics."""
    db, repo, _, _, _, _ = get_services()
    try:
        stats = repo.get_stats()
        return {"status": "success", "stats": stats}
    finally:
        db.close()
```

---

## Step 5: Create Agent Workflow File

### File: `.agents/workflows/use-prompt-lib.md` [NEW FILE]

```markdown
---
description: How to use the prompt library to find and save prompts
---

# Using the Prompt Library

This project includes a self-improving prompt library. Use it to find
proven prompt templates for your tasks and to save successful prompts back.

## Finding a Prompt

If you have access to the `prompt-lib` MCP server, use the
`search_prompts` or `generate_prompt` tool directly.

If MCP is not available, call the REST API:

// turbo
1. Search for a matching prompt:
```bash
curl -X POST http://127.0.0.1:8000/api/generate \
  -H "Content-Type: application/json" \
  -d '{"requirement": "YOUR REQUIREMENT HERE", "refine": true}'
```

## Saving a Successful Prompt (Feedback Loop)

After successfully implementing a feature using a prompt, save it back
to the library so it can be reused and improved:

If you have MCP access, use the `save_successful_prompt` tool with:
- `requirement`: The original task description
- `prompt_used`: The prompt text that worked
- `notes`: Any tweaks or constraints you added

If MCP is not available:

// turbo
2. Save via REST API:
```bash
curl -X POST http://127.0.0.1:8000/api/save \
  -H "Content-Type: application/json" \
  -d '{
    "requirement_text": "The original requirement",
    "used_prompt": "The prompt that worked",
    "notes": "Any implementation notes"
  }'
```

## Browsing the Library

// turbo
3. List all prompts:
```bash
curl http://127.0.0.1:8000/api/prompts
```

// turbo
4. Filter by domain:
```bash
curl http://127.0.0.1:8000/api/prompts?domain=frontend
```
```

---

## Step 6: Rewrite README.md

### File: `README.md` [FULL REWRITE]

```markdown
# 🧠 prompt-lib

> Self-improving prompt library for coding agents

A Python tool that stores, searches, and evolves prompts for AI coding
agents (Copilot, Antigravity). It learns from successful implementations
to serve better prompts over time.

## How It Works

```
Requirement ─→ Analyzer ─→ Searcher ─→ Prompt ─→ Coding Agent
                                                       │
                 Prompt DB ←── Feedback Agent ←────────┘
```

1. You describe what you need
2. The **Analyzer** extracts intent, domain, tags
3. The **Searcher** finds the best matching prompt via semantic search
4. The prompt is refined for your specific requirement
5. After success, the prompt is saved back to the library (MCP or API)

## Quick Start

```bash
# Create virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # macOS/Linux

# Install dependencies
pip install -r requirements.txt

# Start the web UI
python -m prompt_lib.app

# Open http://127.0.0.1:8000
```

## Agent Integration (MCP)

The recommended way to integrate with coding agents is via MCP:

```bash
# Start the MCP server
python -m prompt_lib.mcp_server
```

Available MCP tools:
| Tool | Description |
|------|-------------|
| `search_prompts` | Semantic search across the library |
| `generate_prompt` | Analyze → search → refine → return prompt |
| `save_successful_prompt` | Save a working prompt back (feedback loop) |
| `list_prompts` | Browse/filter the library |
| `get_prompt` | Get full details of a specific prompt |

## CLI Commands

```bash
python -m prompt_lib.cli seed       # Seed with 15 starter prompts
python -m prompt_lib.cli list       # List all prompts
python -m prompt_lib.cli search "query"  # Semantic search
python -m prompt_lib.cli generate "requirement"  # Generate a prompt
python -m prompt_lib.cli save       # Save a successful prompt
python -m prompt_lib.cli stats      # Show statistics
```

## Configuration

Copy `.env.example` to `.env`:

```env
# Database (SQLite default, PostgreSQL optional)
DB_URL=sqlite:///./prompts.db
# DB_URL=postgresql://user:password@localhost:5432/promptlib

# LLM (optional — works offline with keyword-based fallback)
LLM_PROVIDER=offline
OPENAI_API_KEY=sk-your-key-here
LLM_MODEL=gpt-4o-mini
```

## Tech Stack

- **Python** 3.10+ with FastAPI
- **SQLAlchemy** — ORM supporting SQLite and PostgreSQL
- **sentence-transformers** — Local semantic embeddings
- **MCP** — Model Context Protocol for agent integration
- **Typer + Rich** — CLI interface
- **Jinja2** — Web UI templates
```

---

## Verification

### MCP Server
1. Start: `python -m prompt_lib.mcp_server`
2. Configure in `.mcp.json`
3. From an agent, call `search_prompts("login page")` → should return results
4. Call `save_successful_prompt(...)` → should save and return confirmation

### REST API
1. `GET /api/prompts` → returns list of all prompts
2. `GET /api/prompts/{id}` → returns specific prompt
3. `DELETE /api/prompts/{id}` → deletes prompt
4. `GET /api/stats` → returns library statistics
5. `POST /api/save` → saves feedback (existing, now with error handling)

### Agent Workflow
1. Open project in VS Code with Copilot
2. Copilot should detect `.agents/workflows/use-prompt-lib.md`
3. Agent can follow workflow to search and save prompts via REST API
