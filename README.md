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
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # macOS/Linux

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

## REST API

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/generate` | Generate a prompt for a requirement |
| `POST` | `/api/save` | Save a successful prompt (feedback loop) |
| `GET` | `/api/prompts` | List all prompts (filter: `?domain=` `?tag=`) |
| `GET` | `/api/prompts/{id}` | Get a specific prompt by ID |
| `DELETE` | `/api/prompts/{id}` | Delete a prompt |
| `GET` | `/api/stats` | Library statistics |
| `POST` | `/api/seed` | Seed the library with starter prompts |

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
