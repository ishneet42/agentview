# InterViewAR — Quest 3 WebXR HUD + Warp Dashboard

**CalHacks Project**: Empathy-driven VR interview coaching system that helps recruiters detect and respond to candidate stress signals in real time, powered by Groq Whisper + LLaMA, FastAPI,Chroma DB, and Meta Quest 3 WebXR. Shows the analysis in an interactive dashboard and gives the transcription and summary of the interview. 

## Overview

Recurte NeuroLens provides **live, non-intrusive feedback** during presentations or interviews through:

- **Quest 3 WebXR HUD**: Floating billboard showing Pace (WPM), Tension (0-1), names and ≤12-word coaching cues. display of pace, stress, and micro-feedback cues (“slow your tone,” “pause to reassure”)
- **Interactive Dashboard:** Displays trends in stress levels, recovery rate, and interviewer response effectiveness
- **Parallel Multi-Agent System**: Fetch.ai uAgents orchestrating STT, feature extraction, tension scoring, and rule-based coaching
- **No LLMs, No Hume**: Pure rule-based system using ProsodyLite tension scoring

## Architecture

```
Quest 3 Mic → Gateway (FastAPI/WebSocket) → uAgents Pipeline → HUD Updates
                                                 │
                                                 ├─ Ingress Agent
                                                 ├─ STT Agent - Whisper
                                                 ├─ Feature Agent (60s rolling windows)
                                                 ├─ TriggerWord Agent (filler detection)
                                                 ├─ Tension Agent (ProsodyLite scorer)
                                                 ├─ Coach Agent (3×3 rule matrix)
                                                 └─ Broadcaster Agent → Quest HUD + Warp Terminal
```

### Key Components

#### 1. **FastAPI Gateway** (`backend/gateway.py`)
- `/ws/audio`: Accepts 16kHz PCM/Opus from Quest mic
- `/ws/hud`: Sends compact JSON updates every 1-2s
- `POST /start_session`: Create session, optional ASI:One orchestration
- `POST /end_session/{session_id}`: Save aggregates to Chroma

#### 2. **Fetch.ai uAgents** (Parallel, No LLMs)

| Agent | Port | Function |
|-------|------|----------|
| **Ingress** | 8001 | Receives audio frames, publishes to topic |
| **STT** | 8002 | Deepgram streaming → token streams |
| **Feature** | 8003 | Rolling 60s windows → pace_wpm, pause_ratio, loudness_var, pitch_instability |
| **TriggerWord** | 8004 | Scans 14-word filler lexicon → trigger_rate_per_min |
| **Tension** | 8005 | ProsodyLite scorer → tension [0,1] via sigmoid |
| **Coach** | 8006 | 3×3 matrix (Pace × Tension) → ≤12-word cue, 2-3s cooldown |
| **Broadcaster** | 8007 | Merges metrics → pushes to gateway |

#### 3. **WebXR Frontend** (`frontend/`)
- Three.js billboard at ~1.5m, head-locked fallback
- HTML5 Canvas: 2 bars (Pace, Tension), 60s sparkline
- Mic: `getUserMedia(16kHz)` → WebSocket
- Cue fades if unchanged >5s

#### 4. **Warp Terminal HUD** (`warp_hud.py`)
- Rich library: live Pace/Tension/Cue display
- Optional `--camera` flag for laptop webcam preview (judges only)

#### 5. **Storage** (`backend/storage.py`)
- **Chroma**: Session aggregates only (avg/peak tension, avg pace, top trigger rate)
- **No per-point timestamps** — only rolling in-memory buffers

## Metrics & Rules

### Pace (WPM)
- **Target**: 105-155 WPM
- **Below 105**: "Increase pace slightly."
- **Above 155**: "Pause two seconds; breathe."

### Tension (0-1)
- **Target**: 0.35-0.60
- **Formula**: `sigmoid( 0.3×pace_dev + 0.25×pause_ratio + 0.25×cap(trigger_rate,20) + 0.15×loudness_var + 0.05×pitch_instability )`
- **Above 0.65**: "Breathe, slow cadence."
- **Below 0.30**: "Add a bit more energy."

### Filler Lexicon (Editable)
`["um", "uh", "umm", "erm", "ah", "aah", "hmm", "like", "you know", "sort of", "kind of", "actually", "basically", "sorry"]`

### 3×3 Coaching Matrix

| Pace / Tension | Low (<0.30) | Ok (0.35-0.60) | High (>0.65) |
|----------------|-------------|----------------|--------------|
| **Slow (<105)** | "Increase pace slightly." | "Good calm tone. Increase pace." | "Breathe. Then increase pace." |
| **Ok (105-155)** | "Add a bit more energy." | "Great composure—keep this rhythm." | "Breathe, slow cadence." |
| **Fast (>155)** | "Slow down slightly." | "Good energy. Slow down slightly." | "Pause two seconds; breathe." |

## Setup

### Prerequisites
- **Python 3.11+**
- **Docker & Docker Compose**
- **Node.js** (for serving frontend)
- **Meta Quest 3** with browser
- **Deepgram API Key** (required)

### Installation

1. **Clone and navigate**
   ```bash
   git clone <repo-url>
   cd recurte-neurolens
   ```

2. **Configure environment**
   ```bash
   cp .env.sample .env
   # Edit .env and add your DEEPGRAM_API_KEY
   ```

3. **Install dependencies**
   ```bash
   # Backend
   pip install -r backend/requirements.txt

   # Terminal HUD
   pip install rich websockets

   # Optional: Camera preview
   pip install opencv-python
   ```

4. **Build Docker images**
   ```bash
   docker-compose build
   ```

## Running the System

### Option 1: Warp Workflows (Recommended)

If using Warp terminal:

```bash
# Full system (gateway + agents + terminal HUD)
warp workflow run start_all

# Or step by step:
warp workflow run start_backend  # Start Docker services
warp workflow run serve_frontend # Serve Quest 3 page
warp workflow run start_hud      # Launch terminal HUD
```

### Option 2: Manual

**Terminal 1 - Backend:**
```bash
docker-compose up
```

**Terminal 2 - Frontend Server:**
```bash
cd frontend
npx serve -l 5500
```

**Terminal 3 - Warp HUD:**
```bash
python3 warp_hud.py

# With camera preview (for judges)
python3 warp_hud.py --camera
```

**Quest 3:**
1. Open browser
2. Navigate to `http://<laptop-ip>:5500`
3. Click "Start Session"
4. Allow microphone access
5. Enter VR mode

## Usage

### Starting a Session

**Via API:**
```bash
curl -X POST http://localhost:8000/start_session \
  -H "Content-Type: application/json" \
  -d '{"use_asi_one": false}'
```

**Response:**
```json
{
  "session_id": "abc123",
  "status": "active",
  "asi_orchestrated": false
}
```

### Ending a Session

```bash
curl -X POST http://localhost:8000/end_session/abc123
```

**Response:**
```json
{
  "status": "completed",
  "aggregates": {
    "session_id": "abc123",
    "avg_pace": 125.3,
    "peak_pace": 178.2,
    "avg_tension": 0.42,
    "peak_tension": 0.73,
    "top_trigger_rate": 8.5,
    "avg_trigger_rate": 3.2
  }
}
```

### Monitoring

**Gateway health:**
```bash
curl http://localhost:8000/
```

**Agent logs:**
```bash
docker-compose logs -f stt_agent
docker-compose logs -f tension_agent
docker-compose logs -f coach_agent
```

## Project Structure

```
recurte-neurolens/
├── backend/
│   ├── gateway.py              # FastAPI + WebSocket gateway
│   ├── storage.py              # Chroma session aggregates
│   ├── requirements.txt
│   ├── Dockerfile
│   └── agents/
│       ├── ingress_agent.py    # Audio receiver
│       ├── stt_agent.py        # Deepgram STT
│       ├── feature_agent.py    # Rolling window metrics
│       ├── trigger_agent.py    # Filler word detector
│       ├── tension_agent.py    # ProsodyLite scorer
│       ├── coach_agent.py      # Rule-based coach (3×3 matrix)
│       └── broadcaster_agent.py # HUD merger
├── frontend/
│   ├── index.html              # Quest 3 WebXR page
│   ├── app.js                  # Three.js HUD + WebSocket
│   └── style.css
├── warp_hud.py                 # Rich terminal HUD
├── workflows.yaml              # Warp workflows
├── docker-compose.yml
├── .env.sample
└── README.md
```

## Technical Details

### Audio Processing
- **Sample Rate**: 16 kHz
- **Format**: PCM Int16
- **Streaming**: ~50ms chunks via WebSocket
- **STT**: Deepgram Nova-2 with interim results

### Rolling Windows (60s, In-Memory)
- **Token Buffer**: Last 60s of word timestamps → pace_wpm
- **Audio Metrics**: Last 60s of RMS/pitch → loudness_var, pitch_instability
- **Trigger Buffer**: Last 60s of filler words → trigger_rate_per_min
- **No Persistence**: Only session aggregates saved to Chroma

### Tension Scoring (ProsodyLite)

```python
# Normalize components
pace_dev = abs(pace - 130) / 130
trigger_norm = min(trigger_rate / 20, 1.0)

# Weighted sum
weighted = (
    0.30 × pace_dev +
    0.25 × pause_ratio +
    0.25 × trigger_norm +
    0.15 × loudness_var +
    0.05 × pitch_instability
)

# Sigmoid mapping to [0,1]
tension = sigmoid((weighted - 0.5) × 6)
```

### HUD Update Frequency
- **Target**: 1-2 seconds
- **Mechanism**: Broadcaster Agent pushes on 1.5s interval + event-driven
- **Payload**: ~200 bytes JSON

## Optional: ASI:One Orchestration

If `ASI_API_KEY` is provided, the system can delegate agent orchestration to ASI:One:

```bash
curl -X POST http://localhost:8000/start_session \
  -H "Content-Type: application/json" \
  -d '{"use_asi_one": true}'
```

**ASI:One Plan**:
1. Fan out: STT, Feature, TriggerWord (parallel)
2. Route to: Tension Agent
3. Route to: Coach Agent
4. Route to: Broadcaster Agent

## Development

### Running Agents Locally

```bash
cd backend

# Terminal 1 - Gateway
python gateway.py

# Terminal 2 - Ingress
python agents/ingress_agent.py

# Terminal 3 - STT
DEEPGRAM_API_KEY=your_key python agents/stt_agent.py

# ... (repeat for each agent)
```

### Editing Filler Lexicon

Edit `backend/agents/trigger_agent.py`:

```python
FILLER_LEXICON = {
    "um", "uh", "umm",  # Add your fillers here
    "like", "you know",
    # ...
}
```

### Customizing Coach Matrix

Edit `backend/agents/coach_agent.py`:

```python
COACHING_MATRIX = {
    ("slow", "low"): [
        "Your custom cue here.",  # ≤12 words
    ],
    # ...
}
```

## Acceptance Criteria

✅ **In-helmet HUD updates reliably ~1-2s**
✅ **Only shows Pace and Tension + short cue**
✅ **Tension rises with fast speech, high pause_ratio, filler spikes**
✅ **Tension falls after user follows calming cues**
✅ **Warp terminal mirrors Quest values**
✅ **No LLMs or Hume in codebase**
✅ **No per-point timestamps stored**
✅ **Only rolling buffers in memory + optional aggregates**

## Troubleshooting

**Issue**: Quest mic not working
**Fix**: Ensure HTTPS (or localhost exception) for `getUserMedia`

**Issue**: Deepgram connection fails
**Fix**: Check `DEEPGRAM_API_KEY` in `.env`

**Issue**: Agents not communicating
**Fix**: Verify all agents are running and check `docker-compose ps`

**Issue**: HUD not updating
**Fix**: Check WebSocket connections in browser console, verify gateway logs

**Issue**: High latency
**Fix**: Reduce audio chunk size, check network latency to gateway

## Performance

- **HUD Latency**: <500ms (audio → cue)
- **Agent Pipeline**: ~100ms per stage
- **Memory**: ~50MB per agent, ~200MB total
- **CPU**: <20% on modern laptop (8 agents)

## License

MIT License - CalHacks 2025

## Credits

- **Fetch.ai**: uAgents framework
- **Deepgram**: Streaming STT
- **Three.js**: WebXR rendering
- **Rich**: Terminal UI

---

**Built for CalHacks 2025**
InterViewAR — Real-time speech coaching without leaving VR
