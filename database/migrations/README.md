# Migrations

- `0001_initial.py` — creates all tables from the ORM metadata (SQLite & PostgreSQL).
- The application also calls `init_db()` on startup for frictionless local dev.
- For production, adopt **Alembic** (instructions in `0001_initial.py`) so schema
  changes are versioned and reversible. Set `sqlalchemy.url` from `VMIP_DATABASE_URL`.
