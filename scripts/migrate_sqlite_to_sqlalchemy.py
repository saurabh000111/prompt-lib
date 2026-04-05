"""
One-time migration: reads existing prompts.db (raw sqlite3) and
inserts into the new SQLAlchemy-managed database.

Usage: venv\\Scripts\\python.exe scripts/migrate_sqlite_to_sqlalchemy.py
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
