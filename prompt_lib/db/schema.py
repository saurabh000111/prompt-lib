import sqlite3
import os
from prompt_lib.config import settings

def get_db_connection(db_path: str = None) -> sqlite3.Connection:
    path = db_path or settings.db_path
    db_dir = os.path.dirname(path)
    if db_dir and not os.path.exists(db_dir):
        os.makedirs(db_dir)
        
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    # Enable WAL mode for better concurrency
    conn.execute('PRAGMA journal_mode = WAL;')
    return conn

def init_db(db_path: str = None) -> None:
    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS prompts (
            id TEXT PRIMARY KEY,
            version INTEGER NOT NULL DEFAULT 1,
            title TEXT NOT NULL,
            prompt TEXT NOT NULL,
            use_case TEXT NOT NULL,
            tags TEXT NOT NULL,          -- JSON array
            domain TEXT NOT NULL,
            complexity TEXT NOT NULL,
            constraints TEXT NOT NULL DEFAULT '[]',  -- JSON array
            embedding TEXT NOT NULL DEFAULT '[]',    -- JSON array of floats
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            usage_count INTEGER NOT NULL DEFAULT 0,
            success_rate REAL NOT NULL DEFAULT 0.0,
            source_ticket TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_prompts_domain ON prompts(domain);
        CREATE INDEX IF NOT EXISTS idx_prompts_complexity ON prompts(complexity);

        CREATE TABLE IF NOT EXISTS prompt_history (
            id TEXT PRIMARY KEY,
            prompt_id TEXT NOT NULL,
            version INTEGER NOT NULL,
            prompt TEXT NOT NULL,
            use_case TEXT NOT NULL,
            tags TEXT NOT NULL,
            changed_at TEXT NOT NULL,
            FOREIGN KEY (prompt_id) REFERENCES prompts(id)
        );

        CREATE TABLE IF NOT EXISTS usage_log (
            id TEXT PRIMARY KEY,
            prompt_id TEXT NOT NULL,
            used_at TEXT NOT NULL,
            requirement TEXT NOT NULL,
            success INTEGER,  -- NULL = pending, 1 = success, 0 = failure
            FOREIGN KEY (prompt_id) REFERENCES prompts(id)
        );
    """)
    conn.commit()
    conn.close()
