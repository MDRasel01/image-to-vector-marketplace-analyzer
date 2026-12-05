#!/usr/bin/env bash
# One-command local run. Creates a venv, installs deps, starts the app.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m venv .venv 2>/dev/null || true
# shellcheck disable=SC1091
source .venv/bin/activate
pip install --upgrade pip >/dev/null
pip install -r backend/requirements.txt

export VMIP_DATA_DIR="${VMIP_DATA_DIR:-./vmip_data}"
echo "Starting VMIP at http://localhost:8000  (API docs: /docs)"
exec uvicorn vmip.main:app --reload --app-dir backend --host 0.0.0.0 --port 8000
