#!/usr/bin/env bash
# Start AgentViewAR — gateway + Fetch.ai agents
set -e
cd "$(dirname "$0")"

if ! command -v python3 &>/dev/null; then
    echo "Error: python3 not found"
    exit 1
fi

# Virtual env
if [ ! -d ".venv" ]; then
    python3 -m venv .venv
fi
source .venv/bin/activate

pip install -q -r requirements-desktop.txt 2>/dev/null

if [ ! -f ".env" ]; then
    echo "Error: .env not found. Copy .env.sample and add API keys."
    exit 1
fi

DEMO_MODE=$(grep -E "^DEMO_MODE=" .env 2>/dev/null | cut -d= -f2 | tr -d ' ')

echo ""
echo "  AgentViewAR"
echo "  Gateway:  http://localhost:8000"
echo "  Frontend: http://localhost:8000/desktop"
echo ""

if [ "$DEMO_MODE" = "false" ]; then
    echo "  Mode: REAL-TIME (Groq STT + Fetch.ai Agents)"
    echo ""

    cd backend
    python3 fetch_agents.py &
    AGENTS_PID=$!
    sleep 2

    python3 -m uvicorn gateway:app --host 0.0.0.0 --port 8000 --reload &
    GATEWAY_PID=$!

    cleanup() {
        kill $GATEWAY_PID $AGENTS_PID 2>/dev/null
        wait $GATEWAY_PID $AGENTS_PID 2>/dev/null
    }
    trap cleanup EXIT INT TERM
    wait $GATEWAY_PID $AGENTS_PID
else
    echo "  Mode: DEMO (simulated data)"
    echo ""
    cd backend
    python3 -m uvicorn gateway:app --host 0.0.0.0 --port 8000 --reload
fi
