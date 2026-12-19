#!/usr/bin/env bash
# ExInfo one-click start (macOS / Linux). First run installs everything; later runs just start.
set -e
cd "$(dirname "$0")/backend"
PY=$(command -v python3 || command -v python) || { echo "Install Python 3.11+ first."; exit 1; }
[ -d .venv ] || { echo "Setting up ExInfo for the first time..."; "$PY" -m venv .venv; }
. .venv/bin/activate
python -m pip install -q --disable-pip-version-check -r requirements.txt
[ -f .env ] || cp ../.env.example .env
echo "ExInfo is running at http://localhost:8000  (Ctrl+C to stop)"
( sleep 2; (xdg-open http://localhost:8000 || open http://localhost:8000) >/dev/null 2>&1 ) &
exec python -m uvicorn app.main:app --port 8000
