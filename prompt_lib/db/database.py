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
