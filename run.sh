#!/bin/bash
# One-command launcher for macOS and Linux.
# Creates a local virtualenv on first run, installs dependencies,
# starts the app, and opens it in your browser.
set -e
cd "$(dirname "$0")"

PY=python3
command -v "$PY" >/dev/null 2>&1 || {
  echo "Python 3 is required. On macOS: install from https://www.python.org/downloads/"
  echo "or run: brew install python3"
  read -rp "Press Enter to close..."
  exit 1
}

if [ ! -d .venv ]; then
  echo "First run — setting up (this takes a minute)..."
  "$PY" -m venv .venv
fi
source .venv/bin/activate
pip install -q -r requirements.txt

URL="http://127.0.0.1:${PORT:-5000}"
echo "Starting Pre-Market Screener at $URL  (Ctrl+C to stop)"
( sleep 2
  if command -v open >/dev/null 2>&1; then open "$URL"        # macOS
  elif command -v xdg-open >/dev/null 2>&1; then xdg-open "$URL"  # Linux
  fi ) &
exec python app.py
