# System Architecture

## High-Level Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        Meta Quest 3                             │
│  ┌───────────────────────────────────────────────────────┐      │
│  │  WebXR HUD (Three.js + Canvas)                        │      │
│  │  ┌─────────────────────────────────────────────────┐  │      │
│  │  │  "Pause two seconds; breathe."                  │  │      │
│  │  ├─────────────────────────────────────────────────┤  │      │
│  │  │  Pace    ████████████░░░░░  132 WPM            │  │      │
│  │  │  Tension ██████████████░░░  72%                │  │      │
│  │  ├─────────────────────────────────────────────────┤  │      │
│  │  │  60s Recovery: ▁▂▃▄▅▆▇█▇▆▅▄▃▂▁               │  │      │
│  │  └─────────────────────────────────────────────────┘  │      │
│  └───────────────────────────────────────────────────────┘      │
│           │                                    ▲                 │
│           │ 16kHz PCM                         │ HUD JSON         │
│           │ WebSocket                         │ WebSocket        │
└───────────┼────────────────────────────────────┼─────────────────┘
            │                                    │
            ▼                                    │
┌──────────────────────────────────────────────────────────────────┐
│                   FastAPI Gateway (Port 8000)                    │
│  ┌─────────────────┐                    ┌─────────────────┐     │
│  │  /ws/audio      │                    │  /ws/hud        │     │
│  │  (receive PCM)  │                    │  (send updates) │     │
│  └────────┬────────┘                    └────────▲────────┘     │
│           │                                      │               │
│  ┌────────▼──────────────────────────────────────┴────────┐     │
│  │         Audio Queue → HUD Broadcast Queue             │     │
│  └───────────────────────────────────────────────────────┘     │
└────────────────┬──────────────────────────────────▲─────────────┘
                 │                                   │
                 │ Poll audio frames                │ Push HUD data
                 │                                   │
┌────────────────▼───────────────────────────────────┴─────────────┐
│                    Fetch.ai uAgents Pipeline                     │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  Ingress Agent (Port 8001)                               │   │
│  │  - Polls gateway for audio frames                        │   │
│  │  - Publishes to internal audio topic                     │   │
│  └────────────────┬─────────────────────────────────────────┘   │
│                   │                                             │
│                   │ AudioFrame messages                         │
│                   │                                             │
│  ┌────────────────▼─────────────────────────────────────────┐   │
│  │  STT Agent (Port 8002)                                   │   │
│  │  - Deepgram streaming connection                         │   │
│  │  - Emits TokenStream (tokens + timestamps + transcript)  │   │
│  └────────┬───────────────────────────────────────┬─────────┘   │
│           │                                       │             │
│           │ TokenStream                           │             │
│           │                                       │             │
│  ┌────────▼────────────────────┐    ┌────────────▼──────────┐   │
│  │  Feature Agent (Port 8003)  │    │  TriggerWord Agent    │   │
│  │  Rolling 60s windows:       │    │  (Port 8004)          │   │
│  │  - pace_wpm                 │    │  Filler detection:    │   │
│  │  - pause_ratio              │    │  - trigger_rate_per_min│   │
│  │  - loudness_var             │    │  - trigger_ratio      │   │
│  │  - pitch_instability        │    │  Lexicon: 14 words    │   │
│  └────────┬────────────────────┘    └────────────┬──────────┘   │
│           │                                       │             │
│           │ Features                              │ TriggerMetrics │
│           │                                       │             │
│           └───────────────┬───────────────────────┘             │
│                           │                                     │
│                           ▼                                     │
│  ┌────────────────────────────────────────────────────────┐    │
│  │  Tension Agent (Port 8005) - ProsodyLite               │    │
│  │  Formula: sigmoid(                                     │    │
│  │    0.30 × pace_deviation +                             │    │
│  │    0.25 × pause_ratio +                                │    │
│  │    0.25 × cap(trigger_rate, 20) +                      │    │
│  │    0.15 × loudness_var +                               │    │
│  │    0.05 × pitch_instability                            │    │
│  │  )                                                      │    │
│  │  Output: tension ∈ [0, 1]                              │    │
│  └────────────────────────┬───────────────────────────────┘    │
│                           │                                    │
│                           │ TensionScore                       │
│                           │                                    │
│                           ▼                                    │
│  ┌────────────────────────────────────────────────────────┐    │
│  │  Coach Agent (Port 8006) - Rule-Based 3×3 Matrix       │    │
│  │                                                         │    │
│  │  Pace Buckets:  slow (<105), ok (105-155), fast (>155) │    │
│  │  Tension Buckets: low (<0.30), ok (0.35-0.60), high (>0.65) │    │
│  │                                                         │    │
│  │  Matrix (9 templates, ≤12 words each):                 │    │
│  │  ┌──────┬─────────────┬────────────┬──────────────┐    │    │
│  │  │      │ Low Tension │ Ok Tension │ High Tension │    │    │
│  │  ├──────┼─────────────┼────────────┼──────────────┤    │    │
│  │  │ Slow │ "Increase   │ "Good calm"│ "Breathe.    │    │    │
│  │  │      │  pace."     │            │  Then pace." │    │    │
│  │  ├──────┼─────────────┼────────────┼──────────────┤    │    │
│  │  │ Ok   │ "Add energy"│ "Great!"   │ "Breathe,    │    │    │
│  │  │      │             │            │  slow."      │    │    │
│  │  ├──────┼─────────────┼────────────┼──────────────┤    │    │
│  │  │ Fast │ "Slow down" │ "Good, but"│ "Pause;      │    │    │
│  │  │      │             │  slower."  │  breathe."   │    │    │
│  │  └──────┴─────────────┴────────────┴──────────────┘    │    │
│  │                                                         │    │
│  │  Cooldown: 2-3 seconds                                 │    │
│  └────────────────────────┬───────────────────────────────┘    │
│                           │                                    │
│                           │ CoachingCue                        │
│                           │                                    │
│                           ▼                                    │
│  ┌────────────────────────────────────────────────────────┐    │
│  │  Broadcaster Agent (Port 8007)                         │    │
│  │  - Merges latest tension + cue                         │    │
│  │  - Pushes JSON to gateway every 1.5s                   │    │
│  │  - Payload: {pace_wpm, tension, cue, aux_metrics}     │    │
│  └────────────────────────┬───────────────────────────────┘    │
│                           │                                    │
└───────────────────────────┼────────────────────────────────────┘
                            │
                            │ POST /internal/hud_update
                            │
                            ▼
                    [Back to Gateway]
                            │
                            ├─→ Quest 3 HUD (WebSocket)
                            │
                            └─→ Warp Terminal HUD
```

## Data Flow Timing

```
Quest Mic
  │
  ├─ 50ms chunks → Gateway
  │
  ▼
Ingress Agent (polling @ 50ms)
  │
  ├─ Immediate → STT Agent
  │
  ▼
STT Agent (streaming)
  │
  ├─ ~100-200ms → Deepgram → Tokens
  │
  ▼
Feature + TriggerWord (parallel)
  │
  ├─ ~50ms → Rolling window computation
  │
  ▼
Tension Agent
  │
  ├─ ~10ms → Sigmoid calculation
  │
  ▼
Coach Agent (with cooldown)
  │
  ├─ ~5ms → Matrix lookup
  │
  ▼
Broadcaster Agent
  │
  ├─ Every 1.5s → Gateway
  │
  ▼
Quest HUD Update

Total Latency: ~200-400ms (mic → HUD)
```

## Storage Architecture

```
┌──────────────────────────────────────────────────────┐
│                   In-Memory Buffers                  │
│  (Rolling 60s, No Persistence)                       │
│                                                      │
│  ┌────────────────┐  ┌──────────────────┐           │
│  │ Token Buffer   │  │ Audio Metrics    │           │
│  │ deque(1000)    │  │ deque(600)       │           │
│  │ - timestamps   │  │ - rms values     │           │
│  │ - word tokens  │  │ - pitch values   │           │
│  └────────────────┘  └──────────────────┘           │
│                                                      │
│  ┌────────────────┐  ┌──────────────────┐           │
│  │ Trigger Buffer │  │ Tension History  │           │
│  │ deque(500)     │  │ deque(60)        │           │
│  │ - filler words │  │ - sparkline pts  │           │
│  │ - timestamps   │  │ - for HUD only   │           │
│  └────────────────┘  └──────────────────┘           │
└──────────────────────────────────────────────────────┘
                        │
                        │ On session end
                        │
                        ▼
┌──────────────────────────────────────────────────────┐
│              Chroma Vector Store                     │
│  (Optional, Aggregates Only)                         │
│                                                      │
│  Session Document:                                   │
│  {                                                   │
│    "session_id": "abc123",                           │
│    "started_at": "2024-01-15T10:30:00Z",             │
│    "ended_at": "2024-01-15T10:45:00Z",               │
│    "avg_pace": 125.3,                                │
│    "peak_pace": 178.2,                               │
│    "avg_tension": 0.42,                              │
│    "peak_tension": 0.73,                             │
│    "top_trigger_rate": 8.5,                          │
│    "avg_trigger_rate": 3.2                           │
│  }                                                   │
│                                                      │
│  ❌ NOT stored:                                      │
│    - Individual audio frames                         │
│    - Per-point timestamps                            │
│    - Raw transcripts (future feature)                │
│    - Token-level data                                │
└──────────────────────────────────────────────────────┘
```

## Deployment Architecture

```
┌────────────────────────────────────────────────────┐
│                Docker Compose Network              │
│                                                    │
│  ┌──────────────┐  ┌──────────────┐              │
│  │   Gateway    │  │ Ingress Agent│              │
│  │   :8000      │  │   :8001      │              │
│  └──────────────┘  └──────────────┘              │
│                                                   │
│  ┌──────────────┐  ┌──────────────┐              │
│  │  STT Agent   │  │ Feature Agent│              │
│  │   :8002      │  │   :8003      │              │
│  └──────────────┘  └──────────────┘              │
│                                                   │
│  ┌──────────────┐  ┌──────────────┐              │
│  │Trigger Agent │  │Tension Agent │              │
│  │   :8004      │  │   :8005      │              │
│  └──────────────┘  └──────────────┘              │
│                                                   │
│  ┌──────────────┐  ┌──────────────┐              │
│  │ Coach Agent  │  │Broadcaster   │              │
│  │   :8006      │  │   :8007      │              │
│  └──────────────┘  └──────────────┘              │
│                                                   │
│  All containers share: neurolens_network          │
└────────────────────────────────────────────────────┘
           │                          │
           │ Port 8000                │ Internal
           │ (exposed)                │ (container-only)
           │                          │
┌──────────▼──────────┐    ┌──────────▼──────────┐
│  Quest 3 Browser    │    │  Warp Terminal HUD  │
│  http://ip:8000     │    │  python warp_hud.py │
└─────────────────────┘    └─────────────────────┘
```

## WebXR Rendering Pipeline

```
Three.js Scene
  │
  ├─ Camera (eye level: y=1.6)
  │
  ├─ HUD Billboard Mesh
  │    Position: (0, 1.6, -1.5)  // 1.5m ahead
  │    Geometry: PlaneGeometry(1.0, 0.6)
  │    Material: MeshBasicMaterial + CanvasTexture
  │
  └─ Canvas (512×512)
       │
       ├─ Clear: #0f1419
       │
       ├─ Border: #3a86ff stroke
       │
       ├─ Title: "NeuroLens Coach"
       │
       ├─ Cue Text: currentCue (fade after 5s)
       │
       ├─ Pace Bar
       │    Fill: getPaceColor(pace)
       │    Width: pace/200 × barWidth
       │
       ├─ Tension Bar
       │    Fill: getTensionColor(tension)
       │    Width: tension × barWidth
       │
       └─ Sparkline (60 points)
            Path: tensionHistory[]
            Style: #3a86ff stroke

Render Loop (XR session):
  1. Update billboard position (head-locked)
  2. Redraw canvas on HUD updates
  3. Update texture.needsUpdate = true
  4. renderer.render(scene, camera)
```

## Optional ASI:One Orchestration

```
POST /start_session {"use_asi_one": true}
  │
  ▼
Gateway calls ASI:One API
  │
  ▼
ASI:One Execution Plan:
  ┌───────────────────────────────────┐
  │ Phase 1: Parallel Fan-Out         │
  │  ├─ STT Agent                     │
  │  ├─ Feature Agent                 │
  │  └─ TriggerWord Agent             │
  └───────┬───────────────────────────┘
          │
          ▼
  ┌───────────────────────────────────┐
  │ Phase 2: Merge                    │
  │  └─ Tension Agent                 │
  └───────┬───────────────────────────┘
          │
          ▼
  ┌───────────────────────────────────┐
  │ Phase 3: Sequential               │
  │  ├─ Coach Agent                   │
  │  └─ Broadcaster Agent             │
  └───────────────────────────────────┘
```

---

**Parallelization Points:**
1. STT → (Feature || TriggerWord) — Data dependency: tokens
2. (Feature + TriggerWord) → Tension — Merge point
3. Tension → Coach → Broadcaster — Sequential (cue generation)

**Critical Path:**
Mic → Ingress → STT → Feature → Tension → Coach → Broadcaster → Gateway → HUD

**Total Latency Budget:** 400ms
- STT: 200ms
- Feature: 50ms
- Tension: 10ms
- Coach: 5ms
- Broadcast: 10ms
- Network: 25ms
- Render: 16ms (60fps)
- **Total:** ~316ms ✅

