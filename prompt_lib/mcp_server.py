"""
MCP (Model Context Protocol) Server for prompt-lib.

Exposes the prompt library as tools that coding agents
(Copilot, Antigravity, etc.) can call directly.

Write-tools (save_successful_prompt) respect the feedback_mode
config — when set to "direct", they refuse and redirect the
agent to the REST API instead.

Run with: python -m prompt_lib.mcp_server
"""
import logging
from mcp.server.fastmcp import FastMCP

from prompt_lib.config import get_feedback_mode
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
    name="prompt-lib",
    instructions="Self-improving prompt library for coding agents. "
                 "Search, generate, and save reusable prompt templates. "
                 "Some tools may be disabled depending on the feedback_mode setting — "
                 "check get_feedback_mode() first, or call the REST API directly."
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


def _is_mcp_write_allowed() -> bool:
    """Check if MCP write operations are allowed under the current mode."""
    mode = get_feedback_mode()
    # "mcp" or "auto" → MCP writes are allowed
    # "direct" → MCP writes are blocked, must use REST API
    return mode in ("mcp", "auto")


_BYPASS_MSG = (
    "⚠️ MCP feedback is currently **disabled** (feedback_mode='direct').\n\n"
    "The system is configured to bypass MCP for write operations. "
    "Use the REST API directly instead:\n\n"
    "```\n"
    "POST http://127.0.0.1:8000/api/save\n"
    'Content-Type: application/json\n'
    '{"requirement_text": "...", "used_prompt": "...", "notes": "..."}\n'
    "```\n\n"
    "To re-enable MCP feedback:\n"
    "- REST API: `PUT http://127.0.0.1:8000/api/mode` with `{\"mode\": \"mcp\"}`\n"
    "- CLI: `python -m prompt_lib.cli mode --set mcp`\n"
    "- .env: `FEEDBACK_MODE=mcp`"
)


# -----------------------------------------------------------------
# 🔧 MCP TOOLS
# -----------------------------------------------------------------

@mcp.tool()
def get_current_mode() -> str:
    """
    Check the current feedback mode.

    Returns:
        The current mode: 'mcp', 'direct', or 'auto'.
        - 'mcp': All feedback flows through MCP (default behavior).
        - 'direct': Write operations are bypassed in MCP — use REST API instead.
        - 'auto': MCP tools work normally, REST API is also available.
    """
    mode = get_feedback_mode()
    if mode == "direct":
        return (
            f"Current mode: **{mode}**\n\n"
            "MCP write tools (save_successful_prompt) are DISABLED.\n"
            "Use the REST API at http://127.0.0.1:8000/api/save for feedback.\n"
            "Read tools (search, list, get) still work normally."
        )
    return (
        f"Current mode: **{mode}**\n\n"
        "All MCP tools are active. You can search, generate, and save prompts."
    )


@mcp.tool()
def search_prompts(query: str, limit: int = 5) -> str:
    """
    Search the prompt library using semantic search.
    Always available regardless of feedback_mode.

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
    Always available regardless of feedback_mode.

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
        mode = get_feedback_mode()
        if mode == "direct":
            save_hint = (
                "*Feedback mode is 'direct' — save this prompt via REST API "
                "(POST /api/save) instead of MCP.*"
            )
        else:
            save_hint = (
                "*After successfully implementing this feature, call "
                "`save_successful_prompt` to store it back in the library.*"
            )

        return (
            f"## Match: {best.prompt.title} ({score_pct}% match)\n"
            f"**Source ID**: {best.prompt.id} (v{best.prompt.version})\n"
            f"**Domain**: {structured.domain} | **Complexity**: {structured.complexity}\n\n"
            f"---\n\n"
            f"## Prompt\n\n"
            f"{final_prompt}\n\n"
            f"---\n\n"
            f"{save_hint}"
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
    ⚠️ BLOCKED when feedback_mode='direct'. Use REST API instead.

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
    # ── Mode gate ──
    if not _is_mcp_write_allowed():
        return _BYPASS_MSG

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
    Always available regardless of feedback_mode.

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
    Always available regardless of feedback_mode.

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
