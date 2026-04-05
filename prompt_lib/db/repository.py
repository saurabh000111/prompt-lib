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
