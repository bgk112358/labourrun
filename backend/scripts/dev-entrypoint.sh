#!/usr/bin/env bash
set -euo pipefail

cd /workspace

if [ ! -d .venv ]; then
  echo "[dev] creating virtualenv..."
  python -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

if [ -f requirements.txt ]; then
  echo "[dev] installing dependencies..."
  pip install -r requirements.txt
fi

if [ -f app/main.py ]; then
  echo "[dev] starting uvicorn on 0.0.0.0:3307"
  exec uvicorn app.main:app --host 0.0.0.0 --port 3307 --reload --reload-dir app
fi

echo "[dev] app/main.py not found; container is idle."
echo "[dev] run: docker compose exec app bash"
exec sleep infinity
