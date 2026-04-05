import os
from pydantic_settings import BaseSettings
from typing import Literal


class Settings(BaseSettings):
    # Database — supports both SQLite and PostgreSQL
    # SQLite:     sqlite:///./prompts.db  (default, zero-setup)
    # PostgreSQL: postgresql://user:password@localhost:5432/promptlib
    db_url: str = "sqlite:///./prompts.db"

    # Legacy field for backward compatibility
    db_path: str = "./prompts.db"

    # Feedback loop mode
    # "mcp"    — feedback flows through MCP server (agent ↔ MCP ↔ DB)
    # "direct" — feedback bypasses MCP, goes straight to DB via REST API / CLI
    # "auto"   — agent checks MCP availability; falls back to direct if unavailable
    feedback_mode: Literal["mcp", "direct", "auto"] = "auto"

    # LLM Configuration
    llm_provider: str = "offline"  # 'openai', 'gemini', or 'offline'
    openai_api_key: str = ""
    gemini_api_key: str = ""
    llm_model: str = "gpt-4o-mini"

    # Embeddings
    embedding_model: str = "all-MiniLM-L6-v2"

    # Server
    app_host: str = "127.0.0.1"
    app_port: int = 8000

    class Config:
        env_file = ".env"


settings = Settings()

# ── Runtime mode override ──────────────────────────────────────────
# This allows toggling the feedback mode at runtime via the REST API
# or CLI without restarting. The "source of truth" is this module-level
# variable; settings.feedback_mode is the initial default from config.
_runtime_feedback_mode: str = settings.feedback_mode


def get_feedback_mode() -> str:
    """Get the current feedback mode (respects runtime overrides)."""
    return _runtime_feedback_mode


def set_feedback_mode(mode: str) -> str:
    """
    Set the feedback mode at runtime. Returns the new mode.
    Valid values: 'mcp', 'direct', 'auto'
    """
    global _runtime_feedback_mode
    if mode not in ("mcp", "direct", "auto"):
        raise ValueError(f"Invalid feedback mode: {mode!r}. Must be 'mcp', 'direct', or 'auto'.")
    _runtime_feedback_mode = mode
    return _runtime_feedback_mode
