# Tier 2: SQLAlchemy + PostgreSQL Support — Detailed Implementation

## Context

- **Prerequisite**: Tier 1 must be completed first
- **Goal**: Replace raw `sqlite3` with SQLAlchemy ORM so the app supports both SQLite and PostgreSQL via a config switch
- **Default**: SQLite (zero-setup, local dev) — PostgreSQL is opt-in

---

## Step 1: Update dependencies

### File: `requirements.txt`

Add these lines:
```
sqlalchemy>=2.0.30
aiosqlite>=0.20.0
asyncpg>=0.29.0
alembic>=1.13.0
```

### File: `pyproject.toml`

Add to the `dependencies` list:
```toml
"sqlalchemy>=2.0.30",
"aiosqlite>=0.20.0",
"asyncpg>=0.29.0",
"alembic>=1.13.0",
```

Then install: `.venv\Scripts\pip.exe install sqlalchemy aiosqlite asyncpg alembic`

---

## Step 2: Update config.py

### File: `prompt_lib/config.py`

Replace the entire file with:

```python
import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Database — supports both SQLite and PostgreSQL
    # SQLite:     sqlite:///./prompts.db  (default, zero-setup)
    # PostgreSQL: postgresql://user:password@localhost:5432/promptlib
    db_url: str = "sqlite:///./prompts.db"

    # Legacy field for backward compatibility
    db_path: str = "./prompts.db"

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
```

---

## Step 3: Create `database.py` — Engine & Session Factory

### File: `prompt_lib/db/database.py` [NEW FILE]

```python
"""
SQLAlchemy engine and session management.
Supports both SQLite and PostgreSQL via DB_URL config.
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from prompt_lib.config import settings

# Create the SQLAlchemy engine
# For SQLite, we need check_same_thread=False
connect_args = {}
if settings.db_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.db_url,
    connect_args=connect_args,
    echo=False,  # Set to True for SQL debug logging
    pool_pre_ping=True,  # Verify connections before use
)

# Session factory — use this to create sessions
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# Base class for all ORM models
Base = declarative_base()


def get_db() -> Session:
    """
    Creates a new database session.
    Usage:
        db = get_db()
        try:
            # ... use db
        finally:
            db.close()
    """
    db = SessionLocal()
    return db


def init_db() -> None:
    """
    Creates all tables defined in ORM models.
    Safe to call multiple times — only creates tables that don't exist.
    """
    # Import models so they are registered with Base.metadata
    from prompt_lib.db import orm_models  # noqa: F401
    Base.metadata.create_all(bind=engine)
```

---

## Step 4: Create ORM Models

### File: `prompt_lib/db/orm_models.py` [NEW FILE]

```python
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
```

> **IMPORTANT NOTE on JSON columns**: SQLAlchemy's `JSON` type works natively with PostgreSQL's `jsonb`. For SQLite, SQLAlchemy automatically serializes/deserializes JSON to TEXT. No manual `json.dumps`/`json.loads` needed in the repository.

---

## Step 5: Rewrite `repository.py` with SQLAlchemy

### File: `prompt_lib/db/repository.py` [FULL REWRITE]

```python
"""
Prompt repository — CRUD operations using SQLAlchemy sessions.
Same public interface as the original sqlite3 version.
"""
import logging
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func

from prompt_lib.models import PromptCreateInput, PromptEntry, generate_uuid, current_time
from prompt_lib.db.orm_models import PromptModel, PromptHistoryModel, UsageLogModel

logger = logging.getLogger(__name__)


class PromptRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, input_data: PromptCreateInput, embedding: List[float] = None) -> PromptEntry:
        """Create a new prompt entry in the database."""
        now = current_time()
        new_id = generate_uuid()

        db_prompt = PromptModel(
            id=new_id,
            version=1,
            title=input_data.title,
            prompt=input_data.prompt,
            use_case=input_data.use_case,
            tags=input_data.tags,
            domain=input_data.domain,
            complexity=input_data.complexity,
            constraints=input_data.constraints,
            embedding=embedding or [],
            created_at=now,
            updated_at=now,
            usage_count=0,
            success_rate=0.0,
            source_ticket=input_data.source_ticket,
        )
        self.db.add(db_prompt)
        self.db.commit()
        self.db.refresh(db_prompt)
        return self._model_to_entry(db_prompt)

    def get_by_id(self, prompt_id: str) -> Optional[PromptEntry]:
        """Get a single prompt by its ID."""
        row = self.db.query(PromptModel).filter(PromptModel.id == prompt_id).first()
        return self._model_to_entry(row) if row else None

    def get_all(self, domain: str = None, tag: str = None) -> List[PromptEntry]:
        """Get all prompts, optionally filtered by domain and/or tag."""
        query = self.db.query(PromptModel)

        if domain:
            query = query.filter(PromptModel.domain == domain)

        query = query.order_by(PromptModel.updated_at.desc())
        rows = query.all()
        entries = [self._model_to_entry(row) for row in rows]

        # Tag filtering (done in Python because tags is a JSON array)
        if tag:
            tag_lower = tag.lower()
            entries = [e for e in entries if tag_lower in [t.lower() for t in e.tags]]

        return entries

    def update(self, prompt_id: str, updates: dict, new_embedding: List[float] = None) -> Optional[PromptEntry]:
        """Update an existing prompt. Saves previous version to history."""
        db_prompt = self.db.query(PromptModel).filter(PromptModel.id == prompt_id).first()
        if not db_prompt:
            return None

        # Save current version to history before updating
        self._save_history(db_prompt)

        # Apply updates
        db_prompt.version = db_prompt.version + 1
        db_prompt.updated_at = current_time()
        db_prompt.title = updates.get("title", db_prompt.title)
        db_prompt.prompt = updates.get("prompt", db_prompt.prompt)
        db_prompt.use_case = updates.get("use_case", db_prompt.use_case)
        db_prompt.tags = updates.get("tags", db_prompt.tags)
        db_prompt.domain = updates.get("domain", db_prompt.domain)
        db_prompt.complexity = updates.get("complexity", db_prompt.complexity)
        db_prompt.constraints = updates.get("constraints", db_prompt.constraints)
        if new_embedding is not None:
            db_prompt.embedding = new_embedding

        self.db.commit()
        self.db.refresh(db_prompt)
        return self._model_to_entry(db_prompt)

    def delete(self, prompt_id: str) -> bool:
        """Delete a prompt by ID. Returns True if deleted."""
        count = self.db.query(PromptModel).filter(PromptModel.id == prompt_id).delete()
        self.db.commit()
        return count > 0

    def log_usage(self, prompt_id: str, requirement: str) -> str:
        """Log that a prompt was used for a requirement. Returns log ID."""
        log_id = generate_uuid()
        log_entry = UsageLogModel(
            id=log_id,
            prompt_id=prompt_id,
            used_at=current_time(),
            requirement=requirement,
            success=None,
        )
        self.db.add(log_entry)

        # Increment usage count
        db_prompt = self.db.query(PromptModel).filter(PromptModel.id == prompt_id).first()
        if db_prompt:
            db_prompt.usage_count = db_prompt.usage_count + 1

        self.db.commit()
        return log_id

    def mark_usage_success(self, log_id: str, success: bool) -> None:
        """Mark a usage log entry as success/failure and recalculate success rate."""
        log_entry = self.db.query(UsageLogModel).filter(UsageLogModel.id == log_id).first()
        if not log_entry:
            return

        log_entry.success = 1 if success else 0

        # Recalculate success rate for the prompt
        prompt_id = log_entry.prompt_id
        total = self.db.query(func.count(UsageLogModel.id)).filter(
            UsageLogModel.prompt_id == prompt_id,
            UsageLogModel.success.isnot(None)
        ).scalar()
        successes = self.db.query(func.count(UsageLogModel.id)).filter(
            UsageLogModel.prompt_id == prompt_id,
            UsageLogModel.success == 1
        ).scalar()

        if total and total > 0:
            rate = successes / total
            db_prompt = self.db.query(PromptModel).filter(PromptModel.id == prompt_id).first()
            if db_prompt:
                db_prompt.success_rate = rate

        self.db.commit()

    def get_stats(self) -> dict:
        """Get library-wide statistics."""
        total_prompts = self.db.query(func.count(PromptModel.id)).scalar() or 0
        total_usages = self.db.query(func.count(UsageLogModel.id)).scalar() or 0
        avg_success = self.db.query(func.avg(PromptModel.success_rate)).filter(
            PromptModel.usage_count > 0
        ).scalar()

        return {
            "total_prompts": total_prompts,
            "total_usages": total_usages,
            "avg_success_rate": avg_success if avg_success else 0.0,
        }

    def _save_history(self, db_prompt: PromptModel) -> None:
        """Save the current version of a prompt to the history table."""
        history = PromptHistoryModel(
            id=generate_uuid(),
            prompt_id=db_prompt.id,
            version=db_prompt.version,
            prompt=db_prompt.prompt,
            use_case=db_prompt.use_case,
            tags=db_prompt.tags,
            changed_at=current_time(),
        )
        self.db.add(history)

    def _model_to_entry(self, row: PromptModel) -> PromptEntry:
        """Convert a SQLAlchemy PromptModel to a Pydantic PromptEntry."""
        return PromptEntry(
            id=row.id,
            version=row.version,
            title=row.title,
            prompt=row.prompt,
            use_case=row.use_case,
            tags=row.tags if isinstance(row.tags, list) else [],
            domain=row.domain,
            complexity=row.complexity,
            constraints=row.constraints if isinstance(row.constraints, list) else [],
            embedding=row.embedding if isinstance(row.embedding, list) else [],
            created_at=row.created_at,
            updated_at=row.updated_at,
            usage_count=row.usage_count,
            success_rate=row.success_rate,
            source_ticket=row.source_ticket,
        )
```

---

## Step 6: Update `app.py` — Use new DB layer

### File: `prompt_lib/app.py`

Replace the import and `get_services` function:

```python
# OLD imports (remove these):
from prompt_lib.db.schema import init_db, get_db_connection
from prompt_lib.db.repository import PromptRepository

# NEW imports:
from prompt_lib.db.database import init_db, get_db
from prompt_lib.db.repository import PromptRepository
```

Replace the `get_services()` function:
```python
# OLD:
def get_services():
    conn = get_db_connection()
    repo = PromptRepository(conn)
    ...
    return conn, repo, analyzer, searcher, refiner, feedback

# NEW:
def get_services():
    db = get_db()
    repo = PromptRepository(db)
    analyzer = RequirementAnalyzer()
    searcher = PromptSearcher(repo)
    refiner = PromptRefiner()
    feedback = FeedbackAgent()
    return db, repo, analyzer, searcher, refiner, feedback
```

All route handlers already call `conn.close()` — rename `conn` to `db` throughout, and `db.close()` works the same way with SQLAlchemy sessions.

---

## Step 7: Update `cli.py` — Same DB changes

### File: `prompt_lib/cli.py`

Same pattern as app.py:

```python
# OLD imports:
from prompt_lib.db.schema import init_db, get_db_connection

# NEW imports:
from prompt_lib.db.database import init_db, get_db
```

Replace `get_services()`:
```python
def get_services():
    init_db()
    db = get_db()
    repo = PromptRepository(db)
    analyzer = RequirementAnalyzer()
    searcher = PromptSearcher(repo)
    refiner = PromptRefiner()
    feedback = FeedbackAgent()
    return db, repo, analyzer, searcher, refiner, feedback
```

---

## Step 8: Update `.env.example`

### File: `.env.example`

Add at top:
```env
# Database URL
# SQLite (default, zero-setup):  sqlite:///./prompts.db
# PostgreSQL:                    postgresql://user:password@localhost:5432/promptlib
DB_URL=sqlite:///./prompts.db
```

---

## Step 9: Data Migration Script (if needed)

### File: `scripts/migrate_sqlite_to_sqlalchemy.py` [NEW FILE]

Only needed if `prompts.db` has custom data beyond the 15 seed prompts. The script reads the old raw sqlite3 DB and inserts into the new SQLAlchemy-managed DB.

```python
"""
One-time migration: reads existing prompts.db (raw sqlite3) and
inserts into the new SQLAlchemy-managed database.

Usage: .venv\Scripts\python.exe scripts/migrate_sqlite_to_sqlalchemy.py
"""
import sqlite3
import json
from prompt_lib.db.database import init_db, get_db
from prompt_lib.db.orm_models import PromptModel

def migrate():
    # 1. Initialize new schema
    init_db()

    # 2. Read from old DB
    old_conn = sqlite3.connect("./prompts.db")
    old_conn.row_factory = sqlite3.Row
    rows = old_conn.execute("SELECT * FROM prompts").fetchall()

    # 3. Insert into new DB
    db = get_db()
    for row in rows:
        d = dict(row)
        existing = db.query(PromptModel).filter(PromptModel.id == d["id"]).first()
        if existing:
            continue  # Skip duplicates
        db_prompt = PromptModel(
            id=d["id"],
            version=d["version"],
            title=d["title"],
            prompt=d["prompt"],
            use_case=d["use_case"],
            tags=json.loads(d["tags"]),
            domain=d["domain"],
            complexity=d["complexity"],
            constraints=json.loads(d["constraints"]),
            embedding=json.loads(d["embedding"]),
            created_at=d["created_at"],
            updated_at=d["updated_at"],
            usage_count=d["usage_count"],
            success_rate=d["success_rate"],
            source_ticket=d.get("source_ticket"),
        )
        db.add(db_prompt)

    db.commit()
    print(f"Migrated {len(rows)} prompts.")
    db.close()
    old_conn.close()

if __name__ == "__main__":
    migrate()
```

---

## Step 10: Delete old schema.py

### File: `prompt_lib/db/schema.py` [DELETE]

This file is no longer needed — replaced by `database.py` + `orm_models.py`.

---

## Verification

1. Run with SQLite (default): `.venv\Scripts\python.exe -m prompt_lib.app`
2. Test all routes work as before
3. Test CLI: `.venv\Scripts\python.exe -m prompt_lib.cli seed`
4. If PostgreSQL is available, test with: `DB_URL=postgresql://user:pass@localhost/promptlib .venv\Scripts\python.exe -m prompt_lib.app`
