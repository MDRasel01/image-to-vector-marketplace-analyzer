"""Database engine/session management (SQLAlchemy).

Uses SQLite for local development and any SQLAlchemy-supported URL
(PostgreSQL recommended, spec 11.1/12) in production via VMIP_DATABASE_URL.
"""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings

settings = get_settings()

_connect_args = {}
if settings.database_url.startswith("sqlite"):
    _connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.database_url,
    echo=False,
    future=True,
    connect_args=_connect_args,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    """FastAPI dependency: yields a session and always closes it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables. For dev/SQLite. Production uses migrations in
    database/migrations (see docs/operations/runbook.md)."""
    from . import models  # noqa: F401  (register models)

    Base.metadata.create_all(bind=engine)
