#!/usr/bin/env bash
# Start the Internship Research Portal: one uvicorn process serving the API (/api) and the built SPA (/).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"
VENV="$BACKEND/.venv"

# Load internship-portal/.env (if present) into the environment.
if [ -f "$ROOT/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  . "$ROOT/.env"
  set +a
fi

# Python virtualenv + dependencies.
if [ ! -x "$VENV/bin/python" ]; then
  echo "Creating Python virtualenv in backend/.venv"
  PY="$(command -v python3.13 || command -v python3)"
  "$PY" -m venv "$VENV"
fi
if ! "$VENV/bin/python" -c "import fastapi, sqlalchemy, anthropic, openpyxl, tldextract, itsdangerous, uvicorn" 2>/dev/null; then
  echo "Installing backend dependencies"
  "$VENV/bin/pip" install -q -r "$BACKEND/requirements.txt"
fi

# Frontend build (only when dist/ is missing).
if [ ! -f "$FRONTEND/dist/index.html" ]; then
  if command -v npm >/dev/null 2>&1; then
    echo "Building the frontend (npm ci && npm run build)"
    (cd "$FRONTEND" && npm ci && npm run build)
  else
    echo "npm not found: the API will run, but / shows a 'Frontend not built' page." >&2
  fi
fi

mkdir -p "$ROOT/data"
cd "$BACKEND"
exec "$VENV/bin/uvicorn" app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 1
