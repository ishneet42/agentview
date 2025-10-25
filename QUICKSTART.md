# Quick Start Guide

Get Recurte NeuroLens running in 5 minutes.

## Prerequisites

- Python 3.11+
- Docker & Docker Compose
- Meta Quest 3
- Deepgram API Key ([Get one free](https://console.deepgram.com/signup))

## Setup (First Time)

1. **Clone and configure**
   ```bash
   cd recurte-neurolens
   cp .env.sample .env
   ```

2. **Add your Deepgram API key**

   Edit `.env`:
   ```bash
   DEEPGRAM_API_KEY=your_actual_key_here
   ```

3. **Install dependencies**
   ```bash
   # Backend + Agents
   pip install -r backend/requirements.txt

   # Terminal HUD
   pip install rich websockets
   ```

4. **Build Docker images**
   ```bash
   docker-compose build
   ```

## Running the System

### Option 1: Automated (Recommended)

```bash
# Start backend
./start.sh

# In new terminal: Start HUD
python3 warp_hud.py

# In new terminal: Serve frontend
cd frontend && npx serve -l 5500
```

### Option 2: Using Warp Workflows

```bash
warp workflow run start_all
```

Then in Quest 3:
1. Open browser
2. Go to `http://<your-laptop-ip>:5500`
3. Click "Start Session"
4. Allow microphone
5. Enter VR

## What You'll See

**Quest 3 HUD (in VR):**
- Floating billboard ~1.5m ahead
- Two colored bars: Pace (WPM) and Tension (%)
- Coaching cue at top (≤12 words)
- 60-second recovery sparkline

**Warp Terminal:**
- Live metrics mirror
- Pace/Tension bars
- Current coaching cue
- Session statistics

## Testing Without Quest 3

You can test the backend locally:

```bash
# Start backend
docker-compose up

# In new terminal: Monitor HUD stream
python3 warp_hud.py

# In new terminal: Send test audio (requires microphone)
# Open frontend/index.html in Chrome/Firefox
```

## Common Issues

**Port already in use:**
```bash
# Stop all services
docker-compose down

# Check what's using port 8000
lsof -i :8000
```

**Deepgram connection fails:**
- Verify API key in `.env`
- Check internet connection
- Ensure key has credit

**Quest 3 can't connect:**
- Ensure laptop and Quest 3 on same WiFi
- Update `ALLOWED_ORIGINS` in `.env` with your laptop IP
- Use `ipconfig` (Mac) or `ifconfig` (Linux) to find IP

**Agents not starting:**
```bash
# Check logs
docker-compose logs -f

# Rebuild if needed
docker-compose build --no-cache
docker-compose up
```

## Quick Commands

```bash
# View all logs
docker-compose logs -f

# Restart single agent
docker-compose restart stt_agent

# Check health
curl http://localhost:8000/

# Start session
curl -X POST http://localhost:8000/start_session \
  -H "Content-Type: application/json" \
  -d '{"use_asi_one": false}'

# Stop everything
docker-compose down
```

## Next Steps

- Read [README.md](README.md) for full documentation
- Customize filler lexicon in `backend/agents/trigger_agent.py`
- Adjust coaching cues in `backend/agents/coach_agent.py`
- Add ASI:One orchestration with `ASI_API_KEY` in `.env`

## Demo Script (For Judges)

1. **Start system** (backend running, HUD visible on laptop)

2. **Put on Quest 3**, navigate to frontend URL

3. **Click "Start Session"** in Quest browser

4. **Give sample presentation**:
   - Start slow: "Um, hello everyone..."
   - Speed up: "I'm really excited to present..."
   - Add fillers: "You know, like, this is actually..."
   - Watch HUD update with coaching cues

5. **Show laptop terminal** with synchronized metrics

6. **End session**, show aggregates via API

---

**Ready to coach!** 🎤🥽
