#!/usr/bin/env bash
# One command: starts Qdrant, Mailpit (local SMTP), LLM, API + background worker (backend) and the Next.js app (frontend).
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
RUN="$ROOT/.run"; mkdir -p "$RUN"
FE="$ROOT/frontend"
command -v node >/dev/null || { echo "Node 20+ is required for the frontend"; exit 1; }
[ -x "$ROOT/backend/.venv/bin/chatbot-ai" ] || { echo "backend venv missing: cd backend && uv venv --python 3.12 .venv && uv pip install -e ."; exit 1; }

echo "Starting backend (Qdrant, Mailpit, LLM, API, worker)..."
"$ROOT/backend/.venv/bin/chatbot-ai" server start

PORT="${PORT:-3000}"
if [ -f "$RUN/frontend.pid" ] && kill -0 "$(cat "$RUN/frontend.pid")" 2>/dev/null; then
  echo "frontend already running (pid $(cat "$RUN/frontend.pid"))"
else
  [ -d "$FE/node_modules" ] || (cd "$FE" && npm ci)
  # (re)build when sources are newer than the last production build
  if [ ! -f "$FE/.next/BUILD_ID" ] || [ -n "$(find "$FE/src" "$FE/widget" "$FE/package.json" -newer "$FE/.next/BUILD_ID" -print -quit 2>/dev/null)" ]; then
    echo "Building frontend (one-time, ~30s)..."
    (cd "$FE" && npm run build >"$RUN/frontend-build.log" 2>&1) || { echo "frontend build failed: see $RUN/frontend-build.log"; exit 1; }
  fi
  cd "$FE"
  PORT="$PORT" nohup node_modules/.bin/next start -p "$PORT" -H 127.0.0.1 >"$RUN/frontend.log" 2>&1 </dev/null &
  echo $! >"$RUN/frontend.pid"
  cd "$ROOT"
  for _ in $(seq 1 40); do curl -fs "http://127.0.0.1:$PORT/robots.txt" >/dev/null 2>&1 && break; sleep 0.5; done
fi
echo
echo "  App:        http://127.0.0.1:$PORT"
if grep -qE '^CHATBOT_AI_SMTP_USERNAME=.+' "$ROOT/backend/.env" 2>/dev/null; then
  echo "  Emails:     sent through $(grep -E '^CHATBOT_AI_SMTP_HOST=' "$ROOT/backend/.env" | cut -d= -f2- || echo smtp.gmail.com)"
else
  echo "  Emails:     http://127.0.0.1:8025   (local test inbox - set the Gmail lines in backend/.env to send real emails)"
fi
echo "  API docs:   http://127.0.0.1:8000/docs"
echo "  Stop:       ./stop.sh"
