#!/usr/bin/env python3
"""Initial schema migration (spec §12).

For the MVP this creates all tables from the SQLAlchemy metadata, which works
identically on SQLite (dev) and PostgreSQL (production). For production change
management, adopt Alembic:

    pip install alembic
    alembic init database/alembic
    # set sqlalchemy.url from VMIP_DATABASE_URL, then:
    alembic revision --autogenerate -m "initial"
    alembic upgrade head

Run this script directly for a quick, dialect-agnostic create:
    python database/migrations/0001_initial.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from vmip.db import engine, Base  # noqa: E402
from vmip import models  # noqa: F401,E402


def upgrade() -> None:
    Base.metadata.create_all(bind=engine)


def downgrade() -> None:
    Base.metadata.drop_all(bind=engine)


if __name__ == "__main__":
    upgrade()
    print(f"Created {len(Base.metadata.tables)} tables on {engine.url}")
