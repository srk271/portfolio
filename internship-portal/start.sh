#!/usr/bin/env bash
# Start the Internship Research Portal: one uvicorn process serving the API (/api) and the built SPA (/).
# Listens on 127.0.0.1:8000 by default. To expose it on your network, set HOST (e.g. HOST=0.0.0.0) together with
# PORTAL_PASSWORD; without a password the app refuses a non-loopback address unless ALLOW_INSECURE_LAN=1.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"
VENV="$BACKEND/.venv"

# Load internship-portal/.env (if present) into the environment. HOST/PORT given on the command line win.
CLI_HOST="${HOST-}"
CLI_PORT="${PORT-}"
if [ -f "$ROOT/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  . "$ROOT/.env"
  set +a
fi
[ -n "$CLI_HOST" ] && HOST="$CLI_HOST"
[ -n "$CLI_PORT" ] && PORT="$CLI_PORT"

# Bind address and port (overridable from the environment or .env).
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"
export HOST PORT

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
# app.serve checks the bind address (refuses a LAN bind without PORTAL_PASSWORD), then runs uvicorn with 1 worker.
exec "$VENV/bin/python" -m app.serve
