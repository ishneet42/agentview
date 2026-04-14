# AgentViewAR — Multi-Agent Interview Coaching

Real-time interview coaching powered by **Fetch.ai uAgents**, **ASI:One**, and **Groq Whisper**.

Seven autonomous agents analyze speech, detect stress, generate coaching cues, and negotiate decisions — all in real time through your browser.

## Architecture

```
Browser Mic → WebSocket → Groq Whisper STT → Fetch.ai Agent Pipeline → WebSocket → Browser HUD

Agent Pipeline (Bureau on port 8100):
  AnalysisAgent ──┬── SentimentAgent ──┐
                  ├── CoachAgent ──────┤
                  ├── ProfileAgent ────┤── OrchestratorAgent → BroadcasterAgent → HUD
                  └── MemoryAgent ─────┘
```

## Fetch.ai Features

| Feature | Usage |
|---------|-------|
| **Protocols** | 6 typed protocols define agent communication contracts |
| **ctx.storage** | Persistent key-value store for cross-session memory |
| **Agentverse** | All agents registered for discovery on agentverse.ai |
| **Bureau** | Runs 7 agents in a single coordinated process |
| **Agent messaging** | Typed `Model` messages via `ctx.send()` |

## ASI:One Features

| Feature | Usage |
|---------|-------|
| **Model routing** | `asi1-mini` for CoachAgent (fast cues) and ProfileAgent (resume questions) |
| **Chat completions** | Contextual coaching and question generation |

## Agentic AI Patterns

- **Autonomy** — SentimentAgent self-triggers intervention alerts without being asked
- **Negotiation** — OrchestratorAgent resolves conflicts between agents with logged reasoning
- **Memory** — MemoryAgent recalls similar past sessions using distance matching
- **Adaptation** — ProfileAgent tailors questions to uploaded resume content

## Quick Start

```bash
cp .env.sample .env
# Add your GROQ_API_KEY and ASI_ONE_API_KEY

./start_desktop.sh
# Open http://localhost:8000/desktop
```

## Project Structure

```
├── backend/
│   ├── gateway.py          FastAPI server (WebSocket + REST)
│   ├── fetch_agents.py     7 Fetch.ai uAgents with Protocols
│   └── groq_stt.py         Groq Whisper speech-to-text
├── desktop/
│   └── index.html          Browser frontend (webcam + HUD)
├── start_desktop.sh        Launch script
├── requirements-desktop.txt
└── .env.sample
```

## Agents

| # | Agent | Protocol | Role |
|---|-------|----------|------|
| 1 | AnalysisAgent | InterviewAnalysis | Polls transcripts, computes pace/tension, fans out |
| 2 | SentimentAgent | SentimentMonitoring | Autonomous trend detection + intervention |
| 3 | CoachAgent | Coaching | ASI:One coaching cues with rule-matrix fallback |
| 4 | ProfileAgent | CandidateProfile | Resume-aware question generation via ASI:One |
| 5 | MemoryAgent | SessionMemory | Cross-session learning via ctx.storage |
| 6 | OrchestratorAgent | Orchestration | Multi-agent negotiation + conflict resolution |
| 7 | BroadcasterAgent | — | Delivers merged HUD payload to gateway |

## License

MIT
