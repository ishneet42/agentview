#!/bin/bash

# Recurte NeuroLens Startup Script
# Starts gateway, all agents, and terminal HUD

set -e

echo "🚀 Starting Recurte NeuroLens..."
echo ""

# Check for .env file
if [ ! -f .env ]; then
    echo "⚠️  .env file not found!"
    echo "Please copy .env.sample to .env and add your DEEPGRAM_API_KEY"
    exit 1
fi

# Check for DEEPGRAM_API_KEY
if ! grep -q "DEEPGRAM_API_KEY=.*[a-zA-Z0-9]" .env; then
    echo "⚠️  DEEPGRAM_API_KEY not set in .env"
    echo "Please add your Deepgram API key to .env"
    exit 1
fi

# Start Docker services
echo "📦 Starting Docker services (gateway + agents)..."
docker-compose up -d

# Wait for services to be ready
echo "⏳ Waiting for services to start..."
sleep 5

# Check health
echo "🏥 Checking gateway health..."
if curl -s http://localhost:8000/ > /dev/null; then
    echo "✅ Gateway is running"
else
    echo "❌ Gateway failed to start"
    docker-compose logs gateway
    exit 1
fi

# Show running services
echo ""
echo "📊 Running services:"
docker-compose ps

echo ""
echo "✅ Backend ready!"
echo ""
echo "Next steps:"
echo "1. Start terminal HUD:"
echo "   python3 warp_hud.py"
echo ""
echo "2. Serve Quest 3 frontend (in new terminal):"
echo "   cd frontend && npx serve -l 5500"
echo ""
echo "3. Open Quest 3 browser to:"
echo "   http://$(ipconfig getifaddr en0 2>/dev/null || hostname -I | awk '{print $1}'):5500"
echo ""
echo "To stop: docker-compose down"
