#!/usr/bin/env python3
"""Initialise the database schema and seed platforms + verified rules.

Usage:  python scripts/seed_db.py
Honours VMIP_DATABASE_URL / VMIP_DATA_DIR from the environment.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from vmip.db import SessionLocal, init_db  # noqa: E402
from vmip.seed import seed_platforms_and_rules  # noqa: E402


def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        counts = seed_platforms_and_rules(db)
        print(f"Seeded: {counts}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
