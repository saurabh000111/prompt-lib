import json
import logging
from typing import List, Optional
from prompt_lib.models import PromptCreateInput, PromptEntry, generate_uuid, current_time
import sqlite3

logger = logging.getLogger(__name__)

class PromptRepository:
    def __init__(self, db_conn: sqlite3.Connection):
        self.db = db_conn

    def create(self, input_data: PromptCreateInput, embedding: List[float] = None) -> PromptEntry:
        entry = PromptEntry(
            **input_data.model_dump(),
            embedding=embedding or []
        )
        
        cursor = self.db.cursor()
        cursor.execute('''
            INSERT INTO prompts (id, version, title, prompt, use_case, tags, domain, complexity, constraints, embedding, created_at, updated_at, usage_count, success_rate, source_ticket)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            entry.id, entry.version, entry.title, entry.prompt, entry.use_case,
            json.dumps(entry.tags), entry.domain, entry.complexity,
            json.dumps(entry.constraints), json.dumps(entry.embedding),
            entry.created_at, entry.updated_at, entry.usage_count, entry.success_rate, entry.source_ticket
        ))
        self.db.commit()
        return self.get_by_id(entry.id)

    def get_by_id(self, prompt_id: str) -> Optional[PromptEntry]:
        cursor = self.db.cursor()
        cursor.execute("SELECT * FROM prompts WHERE id = ?", (prompt_id,))
        row = cursor.fetchone()
        return self._row_to_entry(row) if row else None

    def get_all(self, domain: str = None, tag: str = None) -> List[PromptEntry]:
        cursor = self.db.cursor()
        query = "SELECT * FROM prompts"
        params = []
        
        if domain:
            query += " WHERE domain = ?"
            params.append(domain)
            
        cursor.execute(query + " ORDER BY updated_at DESC", params)
        rows = cursor.fetchall()
        entries = [self._row_to_entry(row) for row in rows]
        
        if tag:
            tag_lower = tag.lower()
            return [e for e in entries if tag_lower in [t.lower() for t in e.tags]]
            
        return entries

    def update(self, prompt_id: str, updates: dict, new_embedding: List[float] = None) -> Optional[PromptEntry]:
        existing = self.get_by_id(prompt_id)
        if not existing:
            return None

        # Save to history
        self._save_history(existing)

        new_version = existing.version + 1
        now = current_time()
        
        # Merge updates
        title = updates.get("title", existing.title)
        prompt = updates.get("prompt", existing.prompt)
        use_case = updates.get("use_case", existing.use_case)
        tags = updates.get("tags", existing.tags)
        domain = updates.get("domain", existing.domain)
        complexity = updates.get("complexity", existing.complexity)
        constraints = updates.get("constraints", existing.constraints)
        embedding = new_embedding if new_embedding is not None else existing.embedding

        cursor = self.db.cursor()
        cursor.execute('''
            UPDATE prompts SET
                version = ?, title = ?, prompt = ?, use_case = ?, tags = ?,
                domain = ?, complexity = ?, constraints = ?, embedding = ?, updated_at = ?
            WHERE id = ?
        ''', (
            new_version, title, prompt, use_case, json.dumps(tags),
            domain, complexity, json.dumps(constraints), json.dumps(embedding), now, prompt_id
        ))
        self.db.commit()
        return self.get_by_id(prompt_id)

    def delete(self, prompt_id: str) -> bool:
        cursor = self.db.cursor()
        cursor.execute("DELETE FROM prompts WHERE id = ?", (prompt_id,))
        self.db.commit()
        return cursor.rowcount > 0

    def log_usage(self, prompt_id: str, requirement: str) -> str:
        log_id = generate_uuid()
        now = current_time()
        cursor = self.db.cursor()
        cursor.execute('''
            INSERT INTO usage_log (id, prompt_id, used_at, requirement, success)
            VALUES (?, ?, ?, ?, NULL)
        ''', (log_id, prompt_id, now, requirement))
        
        cursor.execute('UPDATE prompts SET usage_count = usage_count + 1 WHERE id = ?', (prompt_id,))
        self.db.commit()
        return log_id

    def mark_usage_success(self, log_id: str, success: bool) -> None:
        cursor = self.db.cursor()
        cursor.execute('UPDATE usage_log SET success = ? WHERE id = ?', (1 if success else 0, log_id))
        
        # Recalculate success rate
        cursor.execute('SELECT prompt_id FROM usage_log WHERE id = ?', (log_id,))
        log = cursor.fetchone()
        if log:
            prompt_id = log['prompt_id']
            cursor.execute('''
                SELECT COUNT(*) as total, SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) as successes
                FROM usage_log WHERE prompt_id = ? AND success IS NOT NULL
            ''', (prompt_id,))
            stats = cursor.fetchone()
            if stats and stats['total'] > 0:
                rate = stats['successes'] / stats['total']
                cursor.execute('UPDATE prompts SET success_rate = ? WHERE id = ?', (rate, prompt_id))
        
        self.db.commit()

    def get_stats(self) -> dict:
        cursor = self.db.cursor()
        cursor.execute('SELECT COUNT(*) as count FROM prompts')
        total = cursor.fetchone()
        
        cursor.execute('SELECT COUNT(*) as count FROM usage_log')
        usages = cursor.fetchone()
        
        cursor.execute('SELECT AVG(success_rate) as avg FROM prompts WHERE usage_count > 0')
        avg = cursor.fetchone()
        
        return {
            "total_prompts": total['count'] if total else 0,
            "total_usages": usages['count'] if usages else 0,
            "avg_success_rate": avg['avg'] if avg and avg['avg'] else 0.0
        }

    def _save_history(self, entry: PromptEntry):
        cursor = self.db.cursor()
        cursor.execute('''
            INSERT INTO prompt_history (id, prompt_id, version, prompt, use_case, tags, changed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            generate_uuid(), entry.id, entry.version, entry.prompt,
            entry.use_case, json.dumps(entry.tags), current_time()
        ))

    def _row_to_entry(self, row: sqlite3.Row) -> PromptEntry:
        d = dict(row)
        d['tags'] = json.loads(d['tags'])
        d['constraints'] = json.loads(d['constraints'])
        d['embedding'] = json.loads(d['embedding'])
        return PromptEntry(**d)
