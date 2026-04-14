"""
AgentViewAR Gateway
FastAPI server that bridges candidate audio/video to interviewer HUD.

Video pipeline:   Candidate cam → WebRTC (peer-to-peer) → Interviewer browser
Audio pipeline:   Candidate mic → WebSocket → Groq STT → transcript_queue → Fetch.ai agents
HUD pipeline:     Fetch.ai agents → POST /internal/hud_update → hud_queue → WebSocket → Interviewer
Signal pipeline:  WebRTC signaling (offer/answer/ICE) relayed via WebSocket
"""

import asyncio
import json
import os
import secrets
import time
from typing import Dict, Optional, Set

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Query, Request, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from groq_stt import get_groq_stt
import db
import auth

load_dotenv()

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

DEMO_MODE = os.getenv("DEMO_MODE", "true").lower() == "true"
PORT = int(os.getenv("PORT", 8000))

import logging
logging.basicConfig(
    level=getattr(logging, os.getenv("LOG_LEVEL", "INFO")),
    format="%(asctime)s  %(name)-12s  %(levelname)-8s  %(message)s",
)
log = logging.getLogger("gateway")

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(title="AgentViewAR Gateway", version="3.0.0")

# Allowed origins: comma-separated list in ALLOWED_ORIGINS env var.
# Default "*" keeps local dev frictionless; set an explicit list in production.
# Note: "*" + allow_credentials=True is rejected by browsers, so we drop
# credentials in wildcard mode.
_origins_raw = os.getenv("ALLOWED_ORIGINS", "*").strip()
if _origins_raw == "*":
    _allowed_origins = ["*"]
    _allow_credentials = False
else:
    _allowed_origins = [o.strip() for o in _origins_raw.split(",") if o.strip()]
    _allow_credentials = True

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=_allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)
log.info(f"CORS allowed origins: {_allowed_origins} (credentials={_allow_credentials})")


def _ws_origin_ok(ws: WebSocket) -> bool:
    """Apply ALLOWED_ORIGINS to WebSocket connections (CORS doesn't cover WS)."""
    if _allowed_origins == ["*"]:
        return True
    origin = ws.headers.get("origin")
    return origin in _allowed_origins

_desktop_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "desktop")
if os.path.isdir(_desktop_dir):
    app.mount("/desktop", StaticFiles(directory=_desktop_dir, html=True), name="desktop")

# ---------------------------------------------------------------------------
# Shared state
# ---------------------------------------------------------------------------

audio_queue: asyncio.Queue = asyncio.Queue(maxsize=100)
hud_data_queue: asyncio.Queue = asyncio.Queue(maxsize=50)
transcript_queue: asyncio.Queue = asyncio.Queue(maxsize=50)
hud_subscribers: Set[WebSocket] = set()

# Sessions: session_id → {interviewer_ws, candidate_ws, created, start_ts}
sessions: Dict[str, dict] = {}

# The single currently-active session for the audio/HUD pipelines.
# The pipeline is single-tenant (one transcript_queue, one hud_data_queue),
# so we tag everything with whichever session is live right now.
active_session_id: Optional[str] = None

# ---------------------------------------------------------------------------
# Background tasks
# ---------------------------------------------------------------------------

FILLER_WORDS = ["um", "uh", "like", "you know", "sort of", "kind of"]


async def audio_processor():
    """Read audio chunks from queue, transcribe with Groq, forward to agents."""
    log.info("Audio processor started (Groq Whisper)")
    stt = get_groq_stt()

    history: list = []
    all_words: list = []
    session_start = time.time()
    speaking_time = 0.0
    filler_count = 0
    pause_count = 0
    last_utterance = time.time()

    while True:
        try:
            chunk = await audio_queue.get()
            result = await stt.process_chunk(chunk["audio_data"])
            if not result or not result["text"]:
                continue

            text = result["text"]
            now = time.time()
            duration = result.get("duration", 0)

            if now - last_utterance > 2.0 and history:
                pause_count += 1
            last_utterance = now
            speaking_time += duration

            filler_count += sum(text.lower().count(f) for f in FILLER_WORDS)

            history.append(text)
            all_words.extend(text.split())
            if len(history) > 60:
                history = history[-60:]

            log.info(f"STT: \"{text}\"  words={len(all_words)}  speaking={speaking_time:.1f}s")

            # Persist transcript (fire-and-forget; DB errors logged, never blocking)
            if active_session_id:
                asyncio.create_task(db.insert_transcript(
                    active_session_id,
                    now - session_start,
                    text,
                    result["word_count"],
                    duration,
                ))

            data = {
                "text": text,
                "word_count": result["word_count"],
                "duration": duration,
                "cumulative_speaking_time": speaking_time,
                "total_words": len(all_words),
                "total_filler_count": filler_count,
                "total_pause_count": pause_count,
                "session_elapsed": now - session_start,
            }
            try:
                transcript_queue.put_nowait(data)
            except asyncio.QueueFull:
                try:
                    transcript_queue.get_nowait()
                    transcript_queue.put_nowait(data)
                except Exception:
                    pass

        except Exception as e:
            log.error(f"Audio processor error: {e}")
            await asyncio.sleep(0.1)


async def hud_broadcaster():
    """Consume hud_data_queue and fan-out to all WebSocket subscribers."""
    log.info("HUD broadcaster started")
    while True:
        try:
            data = await hud_data_queue.get()
            msg = json.dumps(data)
            dead: set = set()
            for ws in hud_subscribers:
                try:
                    await ws.send_text(msg)
                except Exception:
                    dead.add(ws)
            hud_subscribers.difference_update(dead)
        except Exception as e:
            log.error(f"HUD broadcaster error: {e}")
            await asyncio.sleep(0.1)


async def demo_generator():
    """Emit fake HUD data so the frontend works without a mic."""
    import math, random
    log.info("Demo data generator started")
    await asyncio.sleep(2)
    cues = [
        "Great composure — keep this rhythm.",
        "Pause two seconds; breathe.",
        "Increase pace slightly.",
        "You're rushing — slow by 20 WPM.",
        "Perfect pacing — steady as you go.",
    ]
    t = 0
    while True:
        pace = 130 + 20 * math.sin(t / 10) + random.uniform(-5, 5)
        tension = max(0, min(1, 0.5 + 0.2 * math.sin(t / 15) + random.uniform(-0.1, 0.1)))
        await hud_data_queue.put({
            "pace_wpm": pace,
            "tension": tension,
            "cue": cues[t % len(cues)],
            "suggestions": [cues[t % len(cues)]],
            "next_questions": ["Can you tell me more about that?"],
            "trigger_rate_per_min": 8 + random.uniform(-2, 2),
            "pause_ratio": 0.15 + random.uniform(-0.05, 0.05),
            "source": "demo",
        })
        t += 1
        await asyncio.sleep(1.5)


async def session_cleanup():
    """Remove stale sessions older than 2 hours."""
    while True:
        await asyncio.sleep(300)
        now = time.time()
        stale = [sid for sid, s in sessions.items() if now - s["created"] > 7200]
        for sid in stale:
            sessions.pop(sid, None)
            log.info(f"Cleaned up stale session {sid}")


# ---------------------------------------------------------------------------
# Lifecycle
# ---------------------------------------------------------------------------

@app.on_event("startup")
async def startup():
    await db.init()
    auth.warn_if_misconfigured()
    asyncio.create_task(hud_broadcaster())
    asyncio.create_task(session_cleanup())
    if DEMO_MODE:
        asyncio.create_task(demo_generator())
        log.info("Gateway started — DEMO MODE")
    else:
        asyncio.create_task(audio_processor())
        log.info("Gateway started — REAL-TIME (Groq STT → Fetch.ai Agents → HUD)")
        log.info("Run agents separately:  python fetch_agents.py")


# ---------------------------------------------------------------------------
# REST — Sessions
# ---------------------------------------------------------------------------

@app.get("/")
async def root():
    return RedirectResponse(url="/desktop/landing.html")


@app.get("/ice-servers")
async def ice_servers():
    """
    Return ICE servers for WebRTC. STUN is free via Google; TURN is required
    for ~20% of users behind symmetric NATs / corporate firewalls.

    Configure via env vars:
      TURN_URL=turn:global.turn.twilio.com:3478?transport=udp
      TURN_USERNAME=...
      TURN_CREDENTIAL=...
    Multiple TURN URLs may be comma-separated in TURN_URL.
    """
    servers = [
        {"urls": "stun:stun.l.google.com:19302"},
        {"urls": "stun:stun1.l.google.com:19302"},
    ]
    turn_url = os.getenv("TURN_URL", "").strip()
    turn_user = os.getenv("TURN_USERNAME", "").strip()
    turn_cred = os.getenv("TURN_CREDENTIAL", "").strip()
    if turn_url and turn_user and turn_cred:
        urls = [u.strip() for u in turn_url.split(",") if u.strip()]
        servers.append({
            "urls": urls if len(urls) > 1 else urls[0],
            "username": turn_user,
            "credential": turn_cred,
        })
    return {"iceServers": servers}


def _require_interviewer(authorization: Optional[str]) -> None:
    """Accept 'Authorization: Bearer <jwt>'. No-op if auth is disabled."""
    if not auth.is_enabled():
        return
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if not auth.verify_interviewer(token):
        raise HTTPException(401, "Interviewer auth required")


@app.post("/auth/login")
async def auth_login(body: dict):
    """Exchange interviewer password for a JWT (24h)."""
    if not auth.is_enabled():
        # Auth disabled — hand out a stub token so the frontend flow is identical.
        return {"token": "dev", "auth_enabled": False}
    if not auth.check_password(body.get("password", "")):
        raise HTTPException(401, "Invalid password")
    return {"token": auth.issue_interviewer_token(), "auth_enabled": True}


@app.get("/auth/status")
async def auth_status():
    return {"auth_enabled": auth.is_enabled()}


@app.post("/session/create")
async def create_session(request: Request):
    """Interviewer creates a new session → gets a 6-char room code + candidate join token."""
    _require_interviewer(request.headers.get("authorization"))
    sid = secrets.token_hex(3).upper()
    sessions[sid] = {
        "created": time.time(),
        "start_ts": time.time(),
        "interviewer_ws": None,
        "candidate_ws": None,
    }
    await db.create_session(sid)
    log.info(f"Session created: {sid}")
    return {
        "session_id": sid,
        "candidate_token": auth.issue_candidate_token(sid),
    }


@app.post("/session/{sid}/end")
async def end_session(sid: str, request: Request):
    """Interviewer ends the session → DB marks ended_at, in-memory state cleared."""
    _require_interviewer(request.headers.get("authorization"))
    sid = sid.upper()
    global active_session_id
    s = sessions.pop(sid, None)
    if active_session_id == sid:
        active_session_id = None
    summary = await db.compute_summary(sid)
    summary["clean_end"] = bool(s)
    await db.end_session(sid, summary=summary)
    return {"status": "ended", "summary": summary}


@app.get("/session/{sid}/status")
async def session_status(sid: str):
    sid = sid.upper()
    if sid not in sessions:
        raise HTTPException(404, "Session not found")
    s = sessions[sid]
    return {
        "exists": True,
        "interviewer_connected": s["interviewer_ws"] is not None,
        "candidate_connected": s["candidate_ws"] is not None,
    }


# ---------------------------------------------------------------------------
# REST — Agent pipeline
# ---------------------------------------------------------------------------

@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "demo_mode": DEMO_MODE,
        "hud_subscribers": len(hud_subscribers),
        "audio_queue": audio_queue.qsize(),
        "hud_queue": hud_data_queue.qsize(),
        "active_sessions": len(sessions),
    }


@app.post("/internal/hud_update")
async def receive_hud_update(update: dict):
    """Fetch.ai BroadcasterAgent pushes final HUD data here."""
    await hud_data_queue.put(update)
    if active_session_id:
        asyncio.create_task(db.insert_hud_event(active_session_id, update))
    return {"status": "queued"}


@app.get("/internal/transcript_queue")
async def get_transcript():
    """Fetch.ai AnalysisAgent polls this for new transcripts."""
    try:
        return await asyncio.wait_for(transcript_queue.get(), timeout=0.1)
    except asyncio.TimeoutError:
        return None


def _extract_pdf_text(data: bytes) -> str:
    try:
        from pypdf import PdfReader
        import io
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    except Exception as e:
        log.error(f"PDF parse failed: {e}")
        raise HTTPException(status_code=400, detail=f"Could not read PDF: {e}")


def _ingest_resume(text: str):
    text = (text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="No resume text provided")
    if len(text) > 200_000:
        raise HTTPException(status_code=413, detail="Resume too large (>200k chars)")
    if active_session_id:
        asyncio.create_task(db.attach_resume(active_session_id, text))
    try:
        from fetch_agents import load_resume
        result = load_resume(text)
        return {"status": "loaded", "char_count": len(text), **result}
    except ImportError:
        return {"status": "agents_not_running", "char_count": len(text),
                "skills": [], "experiences": []}


@app.post("/upload_resume")
async def upload_resume(request: dict):
    """Upload resume text for CandidateProfileAgent."""
    return _ingest_resume(request.get("text", ""))


@app.post("/upload_resume_file")
async def upload_resume_file(file: UploadFile = File(...)):
    """Upload a PDF or plain-text resume file."""
    data = await file.read()
    if len(data) > 8 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large (>8 MB)")
    name = (file.filename or "").lower()
    ctype = (file.content_type or "").lower()
    if name.endswith(".pdf") or "pdf" in ctype:
        text = _extract_pdf_text(data)
    elif name.endswith((".txt", ".md")) or ctype.startswith("text/"):
        try:
            text = data.decode("utf-8", errors="ignore")
        except Exception:
            raise HTTPException(status_code=400, detail="Could not decode text file")
    else:
        raise HTTPException(
            status_code=415,
            detail="Unsupported file type. Upload a PDF or paste resume text.",
        )
    return _ingest_resume(text)


# ---------------------------------------------------------------------------
# Review (past sessions)
# ---------------------------------------------------------------------------

@app.get("/sessions")
async def list_past_sessions(request: Request, limit: int = 50):
    _require_interviewer(request.headers.get("authorization"))
    return {"sessions": await db.list_sessions(limit=min(max(limit, 1), 200))}


@app.get("/sessions/{sid}")
async def get_past_session(sid: str, request: Request):
    _require_interviewer(request.headers.get("authorization"))
    sid = sid.upper()
    meta = await db.get_session(sid)
    if not meta:
        raise HTTPException(404, "Session not found")
    return {
        "session": meta,
        "transcripts": await db.get_transcripts(sid),
        "hud_events": await db.get_hud_events(sid),
    }


ASI_ONE_API_KEY = os.getenv("ASI_ONE_API_KEY", "")
ASI_ONE_URL = "https://api.asi1.ai/v1/chat/completions"


async def _asi_narrative(system: str, prompt: str) -> Optional[str]:
    if not ASI_ONE_API_KEY:
        return None
    try:
        import aiohttp
        async with aiohttp.ClientSession() as s:
            async with s.post(
                ASI_ONE_URL,
                json={
                    "model": "asi1-mini",
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                    "max_tokens": 600,
                    "temperature": 0.4,
                },
                headers={
                    "Authorization": f"Bearer {ASI_ONE_API_KEY}",
                    "Content-Type": "application/json",
                },
                timeout=aiohttp.ClientTimeout(total=25),
            ) as r:
                if r.status != 200:
                    log.error(f"ASI narrative failed: {r.status}")
                    return None
                data = await r.json()
                return data["choices"][0]["message"]["content"].strip()
    except Exception as e:
        log.error(f"ASI narrative error: {e}")
        return None


def _build_narrative_prompt(session: dict, transcripts: list, hud: list) -> str:
    # Compact the transcript: cap per-turn length and total count to keep tokens sane.
    turns = []
    for t in transcripts[:80]:
        text = (t.get("text") or "").strip()
        if not text:
            continue
        es = t.get("elapsed_s") or 0
        turns.append(f"[{int(es//60)}:{int(es%60):02d}] {text[:220]}")
    transcript_blob = "\n".join(turns) if turns else "(no transcript)"

    # Compact HUD: downsample to ~25 rows.
    hud_rows = []
    step = max(1, len(hud) // 25)
    for h in hud[::step][:25]:
        tn = h.get("tension")
        pw = h.get("pace_wpm")
        al = h.get("alert_level") or "none"
        cue = (h.get("cue") or "")[:80]
        hud_rows.append(
            f"t={h.get('ts','')[-8:]} tension={round(tn*100) if tn is not None else '?'}% "
            f"pace={round(pw) if pw else '?'} alert={al} cue=\"{cue}\""
        )
    hud_blob = "\n".join(hud_rows) if hud_rows else "(no HUD)"

    summary = session.get("summary") or {}

    return (
        f"INTERVIEW SESSION {session.get('id','?')}\n"
        f"Started: {session.get('created_at')}  Ended: {session.get('ended_at') or 'in-progress'}\n"
        f"Aggregate: {json.dumps({k: v for k, v in summary.items() if k != 'narrative'}, default=str)}\n\n"
        f"=== CANDIDATE TRANSCRIPT ===\n{transcript_blob}\n\n"
        f"=== HUD TIMELINE (downsampled) ===\n{hud_blob}\n\n"
        "Write a structured post-interview report as JSON ONLY (no prose outside JSON). Schema:\n"
        "{\n"
        '  "overview": "2-3 sentence summary of how the interview went",\n'
        '  "candidate_strengths": ["3-5 bullets grounded in what they actually said"],\n'
        '  "candidate_weaknesses": ["3-5 bullets"],\n'
        '  "stress_analysis": "1-2 sentences on when/why stress spiked and how they recovered",\n'
        '  "interviewer_grade": "A/B/C/D with one-line justification",\n'
        '  "interviewer_feedback": ["2-4 concrete things the interviewer could do better"],\n'
        '  "recommended_followups": ["2-3 questions to ask in a follow-up round"]\n'
        "}\n"
        "Ground every claim in evidence from the transcript or HUD. Be direct and useful."
    )


@app.get("/interviewer/scorecard")
async def interviewer_scorecard(request: Request):
    """Cross-session rollup: objective stats + LLM meta-narrative on the interviewer."""
    _require_interviewer(request.headers.get("authorization"))
    sessions_data = await db.fetch_completed_with_summary(limit=100)
    if not sessions_data:
        return {"sessions": 0, "stats": None, "narrative": None}

    # Objective rollup
    durations, tensions, peaks, alerts, paces, talk_shares = [], [], [], [], [], []
    grades = []
    feedback_pool = []
    for s in sessions_data:
        sm = s["summary"]
        durations.append(s["duration_s"])
        if sm.get("avg_tension") is not None:
            tensions.append(float(sm["avg_tension"]))
        if sm.get("peak_tension") is not None:
            peaks.append(float(sm["peak_tension"]))
        if sm.get("alert_events") is not None:
            alerts.append(int(sm["alert_events"]))
        if sm.get("avg_pace_wpm"):
            paces.append(float(sm["avg_pace_wpm"]))
        # Talk share = candidate speaking_seconds / session duration
        if sm.get("speaking_seconds") and s["duration_s"]:
            talk_shares.append(min(1.0, sm["speaking_seconds"] / s["duration_s"]))
        narr = sm.get("narrative") or {}
        if isinstance(narr, dict):
            if narr.get("interviewer_grade"):
                grades.append(narr["interviewer_grade"])
            for fb in (narr.get("interviewer_feedback") or [])[:4]:
                feedback_pool.append(fb)

    def avg(xs):
        return round(sum(xs) / len(xs), 3) if xs else None

    stats = {
        "sessions_count": len(sessions_data),
        "total_minutes": round(sum(durations) / 60, 1),
        "avg_duration_min": round(avg(durations) / 60, 1) if durations else None,
        "avg_tension": avg(tensions),
        "avg_peak_tension": avg(peaks),
        "total_alerts": sum(alerts) if alerts else 0,
        "avg_alerts_per_session": avg(alerts),
        "avg_pace_wpm": avg(paces),
        "avg_candidate_talk_share": avg(talk_shares),
        "graded_sessions": len(grades),
    }

    if not ASI_ONE_API_KEY or not feedback_pool:
        return {"sessions": len(sessions_data), "stats": stats, "narrative": None}

    # LLM meta-narrative across per-session feedback
    prompt = (
        f"You are reviewing one interviewer's performance across {len(sessions_data)} interviews.\n\n"
        f"Aggregate metrics:\n{json.dumps(stats, indent=2)}\n\n"
        f"Per-session feedback that prior reports flagged about THIS interviewer "
        f"(deduplicated themes are what matter):\n"
        + "\n".join(f"- {f}" for f in feedback_pool[:60])
        + "\n\n"
        "Produce a JSON-only interviewer scorecard. Schema:\n"
        "{\n"
        '  "overall_grade": "A/B/C/D with one-line justification",\n'
        '  "headline": "1-2 sentence high-level take",\n'
        '  "recurring_strengths": ["3-5 patterns this interviewer does well"],\n'
        '  "recurring_weaknesses": ["3-5 patterns showing up across sessions"],\n'
        '  "coaching_priorities": ["3 specific things to work on next"]\n'
        "}\n"
        "Focus on patterns that repeat — single-session noise should be ignored."
    )
    raw = await _asi_narrative(
        "You are an experienced hiring manager evaluating a fellow interviewer's "
        "performance over many interviews. Output strict JSON.",
        prompt,
    )
    narrative = None
    if raw:
        try:
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.strip("`")
                if cleaned.lower().startswith("json"):
                    cleaned = cleaned[4:].strip()
            narrative = json.loads(cleaned)
        except Exception:
            narrative = {"headline": raw[:500]}

    return {"sessions": len(sessions_data), "stats": stats, "narrative": narrative}


@app.post("/sessions/{sid}/narrative")
async def generate_session_narrative(sid: str, request: Request,
                                     regenerate: bool = False,
                                     cached_only: bool = False):
    _require_interviewer(request.headers.get("authorization"))
    sid = sid.upper()
    meta = await db.get_session(sid)
    if not meta:
        raise HTTPException(404, "Session not found")

    existing = (meta.get("summary") or {}).get("narrative")
    if existing and not regenerate:
        return {"narrative": existing, "cached": True}
    if cached_only:
        return {"narrative": None, "cached": False}

    if not ASI_ONE_API_KEY:
        raise HTTPException(503, "ASI_ONE_API_KEY not configured")

    transcripts = await db.get_transcripts(sid)
    hud = await db.get_hud_events(sid)
    if not transcripts and not hud:
        raise HTTPException(422, "Session has no transcript or HUD data to summarize")

    prompt = _build_narrative_prompt(meta, transcripts, hud)
    raw = await _asi_narrative(
        "You are a senior interview coach producing a post-interview report. "
        "You output strict JSON that matches the requested schema exactly.",
        prompt,
    )
    if not raw:
        raise HTTPException(502, "Narrative generation failed")

    # Try to parse JSON; fall back to storing raw string.
    narrative: dict
    try:
        # strip common code fences
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()
        narrative = json.loads(cleaned)
    except Exception:
        narrative = {"overview": raw}

    await db.merge_summary(sid, {"narrative": narrative})
    return {"narrative": narrative, "cached": False}


# ---------------------------------------------------------------------------
# WebSocket — WebRTC Signaling
# ---------------------------------------------------------------------------

@app.websocket("/ws/signal/{sid}")
async def ws_signal(ws: WebSocket, sid: str, role: str = "", token: str = ""):
    """Relay WebRTC signaling between interviewer and candidate."""
    global active_session_id
    if not _ws_origin_ok(ws):
        await ws.close(code=4403, reason="Origin not allowed")
        return
    sid = sid.upper()
    if sid not in sessions:
        await ws.close(code=4004, reason="Session not found")
        return

    if role not in ("interviewer", "candidate"):
        await ws.close(code=4001, reason="Invalid role")
        return

    # Auth: interviewer → JWT in ?token=...; candidate → signed join token.
    # Both no-op when auth is disabled.
    if role == "interviewer" and not auth.verify_interviewer(token):
        await ws.close(code=4003, reason="Interviewer auth required")
        return
    if role == "candidate" and not auth.verify_candidate(token, sid):
        await ws.close(code=4003, reason="Invalid candidate token")
        return

    await ws.accept()
    session = sessions[sid]
    peer_key = f"{role}_ws"
    other_key = "candidate_ws" if role == "interviewer" else "interviewer_ws"

    session[peer_key] = ws
    # Interviewer joining marks this as the live session for transcript/HUD tagging.
    if role == "interviewer":
        active_session_id = sid
    log.info(f"Signal WS: {role} joined session {sid}")

    # Notify the other party that someone joined
    other_ws = session.get(other_key)
    if other_ws:
        try:
            await other_ws.send_text(json.dumps({
                "type": "peer_joined", "role": role
            }))
        except Exception:
            pass

    # Also notify this party if the peer is already here
    if other_ws:
        try:
            await ws.send_text(json.dumps({
                "type": "peer_joined",
                "role": "candidate" if role == "interviewer" else "interviewer"
            }))
        except Exception:
            pass

    try:
        while True:
            raw = await ws.receive_text()
            msg = json.loads(raw)
            # Relay to the other party
            other = session.get(other_key)
            if other:
                try:
                    await other.send_text(raw)
                except Exception:
                    pass
    except WebSocketDisconnect:
        pass
    finally:
        session[peer_key] = None
        if role == "interviewer" and active_session_id == sid:
            active_session_id = None
        log.info(f"Signal WS: {role} left session {sid}")
        # Notify other party
        other = session.get(other_key)
        if other:
            try:
                await other.send_text(json.dumps({
                    "type": "peer_left", "role": role
                }))
            except Exception:
                pass


# ---------------------------------------------------------------------------
# WebSocket — Audio & HUD
# ---------------------------------------------------------------------------

@app.websocket("/ws/audio")
async def ws_audio(ws: WebSocket, sid: str = "", token: str = ""):
    """Receive candidate's 16 kHz PCM audio for STT analysis."""
    if not _ws_origin_ok(ws):
        await ws.close(code=4403, reason="Origin not allowed")
        return
    # When auth is enabled, require the candidate token bound to a real session.
    # We don't verify sid against the in-memory map here because the audio WS
    # may briefly outlive the signaling WS during reconnects.
    if auth.is_enabled():
        if not sid or not auth.verify_candidate(token, sid):
            await ws.close(code=4403, reason="Invalid candidate token")
            return
    await ws.accept()
    log.info("Audio WebSocket connected")
    try:
        while True:
            data = await ws.receive_bytes()
            await audio_queue.put({"audio_data": data, "sample_rate": 16000})
    except WebSocketDisconnect:
        log.info("Audio WebSocket disconnected")


@app.websocket("/ws/hud")
async def ws_hud(ws: WebSocket, token: str = ""):
    """Push HUD updates to interviewer browser."""
    if not _ws_origin_ok(ws):
        await ws.close(code=4403, reason="Origin not allowed")
        return
    if auth.is_enabled() and not auth.verify_interviewer(token):
        await ws.close(code=4403, reason="Interviewer auth required")
        return
    await ws.accept()
    hud_subscribers.add(ws)
    log.info(f"HUD WebSocket connected  (total={len(hud_subscribers)})")
    try:
        while True:
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        pass
    finally:
        hud_subscribers.discard(ws)
        log.info(f"HUD WebSocket disconnected  (total={len(hud_subscribers)})")


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT)
