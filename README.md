# 🧠 prompt-lib

> Self-improving prompt library for coding agents

A CLI tool that stores, searches, and evolves prompts for AI coding agents (Copilot, Antigravity). It learns from successful feature implementations to serve better prompts over time.

## Quick Start

```bash
# Install dependencies
npm install

# Seed the library with common prompts
npm run dev -- seed

# Generate a prompt for your requirement
npm run dev -- generate "I need a login page with OAuth support for Google and GitHub"

# Feed the generated .prompt.md to your coding agent

# After success, save the prompt back to the library
npm run dev -- save
```

## Commands

| Command | Description |
|---------|-------------|
| `seed` | Seed the DB with 15 common prompt templates |
| `list` | List all prompts (`--domain`, `--tag` filters) |
| `search <query>` | Search prompts by text |
| `generate <requirement>` | Analyze requirement → match → refine → output `.prompt.md` |
| `add` | Manually add a prompt |
| `save` | Save a successful prompt back (feedback loop) |
| `show <id>` | Show full prompt details |
| `stats` | Show library statistics |
| `delete <id>` | Delete a prompt |

## How It Works

```
Requirement ─→ Analyzer ─→ Searcher ─→ .prompt.md ─→ Coding Agent
                                                          │
                 Prompt DB ←── Feedback Agent ←────────────┘
```

1. You describe what you need (or paste a Jira ticket)
2. The **Analyzer** extracts intent, domain, tags
3. The **Searcher** finds the best matching prompt and refines it
4. A `.prompt.md` file is generated for your coding agent
5. After successful implementation, `save` stores the prompt back

## Configuration

Copy `.env.example` to `.env` and configure:

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-your-key
LLM_MODEL=gpt-4o-mini
```

> **Note:** The tool works without an API key using keyword-based fallback. The LLM enhances analysis and prompt refinement.

## Tech Stack

- **TypeScript** + Node.js
- **SQLite** (better-sqlite3) — zero-setup database
- **Commander** — CLI framework
- **OpenAI API** — for smart analysis (optional)
