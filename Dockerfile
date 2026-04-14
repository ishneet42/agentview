FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# System deps (ffmpeg is useful if Groq STT ever needs local decoding; keep slim)
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-desktop.txt ./
RUN pip install -r requirements-desktop.txt

COPY backend ./backend
COPY desktop ./desktop
COPY start.sh ./start.sh
RUN chmod +x ./start.sh

# Gateway HTTP + WebSocket
EXPOSE 8000
# Fetch.ai Bureau (internal; not strictly needed externally)
EXPOSE 8100

# Basic healthcheck against the gateway
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/health || exit 1

CMD ["./start.sh"]
