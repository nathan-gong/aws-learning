#!/usr/bin/env bash
# Start the local API Gateway stand-in on http://127.0.0.1:8080.
#   ./bridge.sh              normal
#   ./bridge.sh --delay 1.5  slow every request, to see the app's loading states
# Stop the coding exercise's mock-server first: both use port 8080.

. "$(dirname "$0")/../_env.sh"

if [ ! -x "$LEARN_ROOT/.venv/bin/python" ]; then
  echo "Missing .venv. Run: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
  exit 1
fi
exec "$LEARN_ROOT/.venv/bin/python" "$LEARN_ROOT/07-mobile-backend/bridge.py" "$@"
