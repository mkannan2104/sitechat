#!/usr/bin/env bash
# Stops the frontend and the backend services started by start.sh. Pass --with-qdrant to also stop the Qdrant container.
ROOT="$(cd "$(dirname "$0")" && pwd)"
if [ -f "$ROOT/.run/frontend.pid" ]; then kill "$(cat "$ROOT/.run/frontend.pid")" 2>/dev/null && echo "frontend stopped"; rm -f "$ROOT/.run/frontend.pid"; fi
"$ROOT/backend/.venv/bin/chatbot-ai" server stop "$@"
