# Operations Runbook

## Local development
```bash
pip install -r backend/requirements.txt
uvicorn vmip.main:app --app-dir backend --reload
```
SQLite DB + verified rules are created/seeded on startup. Data dir: `VMIP_DATA_DIR`.

## Production configuration (env)
- `VMIP_ENV=production`, strong `VMIP_SECRET_KEY`, explicit `VMIP_CORS_ORIGINS`.
- **Database:** `VMIP_DATABASE_URL=postgresql+psycopg://…` + run migrations
  (`python database/migrations/0001_initial.py` or Alembic).
- **Storage:** `VMIP_STORAGE_BACKEND=s3` + `VMIP_S3_*` + credentials via a secrets
  manager (never in source). Downloads then use signed, short-lived URLs.
- **Jobs:** `VMIP_JOB_BACKEND=celery` + `VMIP_REDIS_URL`; run
  `celery -A workers.celery_app worker` (add repo root to `PYTHONPATH`).
- **HTTPS/TLS** terminated at the proxy; secure cookies; rate limiting on
  `/assets`, `/vector-jobs`, `/analysis-jobs`.

## Authentication (must replace MVP)
The MVP identifies tenants via `X-User-Email`. Replace `api/deps.current_user`
with OAuth/JWT/session auth. Ownership helpers (`owned_project/asset/artifact`)
remain unchanged.

## External credentials & setup
- **Market connectors** (`VMIP_GOOGLE_TRENDS_ENABLED`, `VMIP_MARKET_SUPPLY_API_KEY`):
  implement a permitted/licensed adapter in `market_intelligence/connectors/`.
  Until configured, the UI shows `unavailable` (never fabricated numbers).
- **OCR** (IP text scan): install system `tesseract` + `pytesseract`.
- **Probability model:** collect ≥ `VMIP_MIN_OUTCOMES` labelled outcomes, run
  `prediction/evaluation/calibration.py`, register a `ModelVersion(status='enabled')`,
  then set `VMIP_ENABLE_PROBABILITY=true`.

## Backups & retention
- Back up the database and object storage bucket regularly; test restore.
- Set retention for original images, vectors, reports and logs per policy.
- Deletion/export of user data: implement via `Project`/`Asset` cascade + storage
  delete (interface present in `storage.py`).

## Monitoring (spec §15)
Track job duration, failure rate, queue depth, CPU/RAM, file sizes. Avoid logging
image contents or sensitive metadata.
