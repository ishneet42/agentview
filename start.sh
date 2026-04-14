#!/usr/bin/env bash
# Container entrypoint — runs Fetch.ai Bureau + FastAPI gateway in one process group.
# If either dies, the container exits so the platform (Fly/Render/etc.) restarts us.

set -e
cd "$(dirname "$0")"

PORT="${PORT:-8000}"
DEMO_MODE="${DEMO_MODE:-false}"

cd backend

if [ "$DEMO_MODE" = "false" ]; then
    echo "Starting Fetch.ai Bureau..."
    python3 fetch_agents.py &
    AGENTS_PID=$!
    sleep 2
else
    echo "DEMO_MODE=true — skipping Bureau"
    AGENTS_PID=""
fi

echo "Starting gateway on :$PORT"
python3 -m uvicorn gateway:app --host 0.0.0.0 --port "$PORT" &
GATEWAY_PID=$!

# Forward SIGTERM/SIGINT to children so the platform can shut us down cleanly.
term() {
    [ -n "$AGENTS_PID" ] && kill -TERM "$AGENTS_PID" 2>/dev/null || true
    kill -TERM "$GATEWAY_PID" 2>/dev/null || true
}
trap term TERM INT

# Exit as soon as either process exits (container restarts).
if [ -n "$AGENTS_PID" ]; then
    wait -n "$GATEWAY_PID" "$AGENTS_PID"
else
    wait "$GATEWAY_PID"
fi
EXIT_CODE=$?

term
wait 2>/dev/null || true
exit $EXIT_CODE
