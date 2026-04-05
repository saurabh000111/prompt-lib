"""
SQLAlchemy ORM models for the prompt library.
Maps to the same schema as the original raw SQL tables.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Integer, Float, Text, ForeignKey, Index, JSON
)
from prompt_lib.db.database import Base


def _generate_uuid() -> str:
    return str(uuid.uuid4())


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class PromptModel(Base):
    """Main prompts table — stores reusable prompt templates."""
    __tablename__ = "prompts"

    id = Column(String, primary_key=True, default=_generate_uuid)
    version = Column(Integer, nullable=False, default=1)
    title = Column(String, nullable=False)
    prompt = Column(Text, nullable=False)
    use_case = Column(Text, nullable=False)
    tags = Column(JSON, nullable=False, default=list)         # ["react", "form"]
    domain = Column(String, nullable=False)                    # "frontend", "backend", etc.
    complexity = Column(String, nullable=False, default="medium")  # "low", "medium", "high"
    constraints = Column(JSON, nullable=False, default=list)   # ["Must be accessible"]
    embedding = Column(JSON, nullable=False, default=list)     # [0.123, -0.456, ...]
    created_at = Column(String, nullable=False, default=_utc_now_iso)
    updated_at = Column(String, nullable=False, default=_utc_now_iso)
    usage_count = Column(Integer, nullable=False, default=0)
    success_rate = Column(Float, nullable=False, default=0.0)
    source_ticket = Column(String, nullable=True)

    __table_args__ = (
        Index("idx_prompts_domain", "domain"),
        Index("idx_prompts_complexity", "complexity"),
    )


class PromptHistoryModel(Base):
    """Tracks previous versions of prompts for audit/rollback."""
    __tablename__ = "prompt_history"

    id = Column(String, primary_key=True, default=_generate_uuid)
    prompt_id = Column(String, ForeignKey("prompts.id"), nullable=False)
    version = Column(Integer, nullable=False)
    prompt = Column(Text, nullable=False)
    use_case = Column(Text, nullable=False)
    tags = Column(JSON, nullable=False)
    changed_at = Column(String, nullable=False, default=_utc_now_iso)


class UsageLogModel(Base):
    """Tracks each time a prompt is used for a requirement."""
    __tablename__ = "usage_log"

    id = Column(String, primary_key=True, default=_generate_uuid)
    prompt_id = Column(String, ForeignKey("prompts.id"), nullable=False)
    used_at = Column(String, nullable=False, default=_utc_now_iso)
    requirement = Column(Text, nullable=False)
    success = Column(Integer, nullable=True)  # NULL=pending, 1=success, 0=failure
