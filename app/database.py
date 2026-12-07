"""SQLAlchemy engine, session factory, and FastAPI database session dependency."""

from __future__ import annotations

import os
from collections.abc import Iterator

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://gh_user:gh_pass@localhost:5432/global_health",
)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_session_factory() -> sessionmaker[Session]:
    """Return the configured SQLAlchemy session factory."""
    return SessionLocal


def get_db() -> Iterator[Session]:
    """FastAPI dependency: yield one database session per request and always close it."""
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()
