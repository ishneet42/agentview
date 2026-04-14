"""
AgentViewAR — Fetch.ai Multi-Agent Interview Coaching System

Seven autonomous uAgents connected via typed Protocols, using ctx.storage
for persistence, Agentverse for discovery, and ASI:One for LLM inference.

Agents
------
1. AnalysisAgent          Polls gateway, computes speech metrics, fans out.
2. SentimentAgent         Autonomous trend detection and intervention.
3. CoachAgent             Real-time coaching cues via ASI:One (asi1-mini).
4. CandidateProfileAgent  Resume-aware question generation via ASI:One.
5. MemoryAgent            Cross-session learning with ctx.storage.
6. OrchestratorAgent      Multi-agent negotiation and conflict resolution.
7. BroadcasterAgent       Delivers merged HUD payload to gateway.

Fetch.ai features: Protocols · ctx.storage · Agentverse · Bureau · Agent messaging
ASI:One features:  Model routing (asi1-mini for coach & profile agents)
"""

import asyncio
import math
import os
import time
from collections import deque
from datetime import datetime
from typing import Dict, List, Optional

import aiohttp
from dotenv import load_dotenv
from uagents import Agent, Bureau, Context, Model, Protocol

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

ASI_ONE_API_KEY = os.getenv("ASI_ONE_API_KEY", "")
ASI_ONE_URL = "https://api.asi1.ai/v1/chat/completions"
GATEWAY_URL = os.getenv("GATEWAY_URL", "http://localhost:8000")
AGENTVERSE_URL = os.getenv("AGENTVERSE_URL", "https://agentverse.ai")
TARGET_PACE = 130.0

ASI_MODELS = {
    "coach": "asi1-mini",
    "profile": "asi1-mini",
}

# ---------------------------------------------------------------------------
# Protocols & Message Models
# ---------------------------------------------------------------------------

interview_protocol = Protocol(name="InterviewAnalysis", version="2.0.0")
sentiment_protocol = Protocol(name="SentimentMonitoring", version="2.0.0")
coaching_protocol = Protocol(name="Coaching", version="2.0.0")
profile_protocol = Protocol(name="CandidateProfile", version="2.0.0")
memory_protocol = Protocol(name="SessionMemory", version="2.0.0")
orchestration_protocol = Protocol(name="Orchestration", version="2.0.0")


class MetricsMsg(Model):
    pace_wpm: float
    tension: float
    filler_count: int
    pause_count: int
    recent_text: str
    session_elapsed: float
    talk_ratio: float = 0.0
    silence_s: float = 0.0
    last_utterance_ts: float = 0.0


class SentimentVerdict(Model):
    alert_level: str
    trend: str
    override_suggestion: str
    reasoning: str
    confidence: float
    tension_history: list


class CoachSuggestion(Model):
    suggestion: str
    next_question: str
    source: str
    pace_bucket: str
    tension_bucket: str
    model_used: str


class ProfileInsight(Model):
    suggested_question: str
    reasoning: str
    relevance_score: float
    resume_context: str
    model_used: str


class MemoryRecall(Model):
    similar_session_id: str
    what_worked: str
    what_failed: str
    recommended_approach: str
    similarity_score: float


class OrchestratorDecision(Model):
    final_suggestion: str
    final_question: str
    alert_level: str
    trend: str
    agent_contributions: dict
    negotiation_log: str
    pace_wpm: float
    tension: float
    filler_count: int
    pause_count: int
    talk_ratio: float = 0.0
    silence_s: float = 0.0
    last_utterance_ts: float = 0.0


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_agent(name: str, seed: str, port: int, protocols: list, **extra_meta) -> Agent:
    """Create an agent with standard Agentverse config."""
    meta = {"protocols": protocols, **extra_meta}
    return Agent(
        name=name,
        seed=seed,
        port=port,
        endpoint=[f"http://localhost:{port}/submit"],
        agentverse=AGENTVERSE_URL,
        publish_agent_details=True,
        metadata=meta,
    )


async def _asi_one(model: str, system: str, prompt: str,
                   max_tokens: int = 80, temp: float = 0.7) -> Optional[str]:
    """Call the ASI:One chat API. Returns None on failure."""
    if not ASI_ONE_API_KEY:
        return None
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(
                ASI_ONE_URL,
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                    "max_tokens": max_tokens,
                    "temperature": temp,
                },
                headers={
                    "Authorization": f"Bearer {ASI_ONE_API_KEY}",
                    "Content-Type": "application/json",
                },
                timeout=aiohttp.ClientTimeout(total=5),
            ) as r:
                if r.status == 200:
                    data = await r.json()
                    return data["choices"][0]["message"]["content"].strip()
                return None
    except Exception:
        return None


def _buckets(pace: float, tension: float):
    p = "slow" if pace < 105 else ("fast" if pace > 155 else "ok")
    t = "low" if tension < 0.3 else ("high" if tension > 0.65 else "ok")
    return p, t


# ---------------------------------------------------------------------------
# Agent 1 — Analysis
# ---------------------------------------------------------------------------

analysis_agent = _make_agent(
    "analysis_agent", "agentviewar_analysis_v3_2025", 8101,
    ["InterviewAnalysis"],
)

_last_utterance_ts: float = 0.0
_last_metrics_snapshot: dict = {}


@interview_protocol.on_interval(period=0.5)
async def poll_transcripts(ctx: Context):
    global _last_utterance_ts, _last_metrics_snapshot
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(
                f"{GATEWAY_URL}/internal/transcript_queue",
                timeout=aiohttp.ClientTimeout(total=1),
            ) as r:
                if r.status != 200:
                    return
                data = await r.json()
                if data is None:
                    return

        text = data.get("text", "")
        total_words = data.get("total_words", 0)
        speak_time = data.get("cumulative_speaking_time", 0)
        fillers = data.get("total_filler_count", 0)
        pauses = data.get("total_pause_count", 0)
        elapsed = data.get("session_elapsed", 0)

        now = time.time()
        if text and text.strip():
            _last_utterance_ts = now
        silence_s = (now - _last_utterance_ts) if _last_utterance_ts else 0.0
        talk_ratio = min(1.0, speak_time / max(elapsed, 1.0)) if elapsed else 0.0

        pace = 0.0
        if speak_time > 1.0 and total_words > 2:
            pace = min(200, (total_words / speak_time) * 60)

        tension = 0.0
        if pace > 0:
            dev = abs(pace - TARGET_PACE) / TARGET_PACE
            tension = max(0.0, min(1.0, 0.3 + dev * 0.5 + (fillers / 20) * 0.2))

        n = (ctx.storage.get("n_transcripts") or 0) + 1
        ctx.storage.set("n_transcripts", n)
        ctx.logger.info(f"[{n}] pace={pace:.0f} tension={tension:.2f} fillers={fillers} talk={talk_ratio:.0%}")

        _last_metrics_snapshot = {
            "pace_wpm": pace, "tension": tension, "filler_count": fillers,
            "pause_count": pauses, "talk_ratio": talk_ratio,
            "silence_s": silence_s, "last_utterance_ts": _last_utterance_ts,
        }

        msg = MetricsMsg(
            pace_wpm=pace, tension=tension, filler_count=fillers,
            pause_count=pauses, recent_text=text, session_elapsed=elapsed,
            talk_ratio=talk_ratio, silence_s=silence_s,
            last_utterance_ts=_last_utterance_ts,
        )
        for dest in (sentiment_agent, coach_agent, profile_agent, memory_agent):
            await ctx.send(dest.address, msg)

    except Exception:
        pass


analysis_agent.include(interview_protocol)

# ---------------------------------------------------------------------------
# Agent 2 — Sentiment (autonomous)
# ---------------------------------------------------------------------------

sentiment_agent = _make_agent(
    "sentiment_agent", "agentviewar_sentiment_v3_2025", 8102,
    ["SentimentMonitoring"], autonomous=True,
)

_tension_window: deque = deque(maxlen=20)
_intervention_count = 0


@sentiment_protocol.on_message(model=MetricsMsg)
async def analyze_sentiment(ctx: Context, sender: str, msg: MetricsMsg):
    global _intervention_count
    _tension_window.append(msg.tension)
    history = list(_tension_window)

    # Trend detection
    trend, confidence = "stable", 0.5
    if len(history) >= 6:
        recent = sum(history[-3:]) / 3
        older = sum(history[-6:-3]) / 3
        delta = recent - older
        if delta > 0.15:
            trend, confidence = "spiraling", min(0.95, 0.6 + abs(delta))
        elif delta > 0.05:
            trend, confidence = "declining", min(0.85, 0.5 + abs(delta))
        elif delta < -0.10:
            trend, confidence = "improving", min(0.9, 0.5 + abs(delta))
        else:
            confidence = 0.7

    # Autonomous intervention decision
    alert, override, reason = "none", "", ""
    if msg.tension > 0.8 and trend in ("spiraling", "declining"):
        alert = "urgent"
        override = "STOP. Take a deep breath. Give them a moment."
        reason = f"Tension {msg.tension:.0%}, {trend}. Candidate in distress."
        _intervention_count += 1
    elif msg.tension > 0.65 and trend == "spiraling":
        alert = "intervene"
        override = "Switch to an easier question. Let them recover."
        reason = f"Tension rising sharply ({msg.tension:.0%})."
        _intervention_count += 1
    elif msg.tension > 0.55 and trend == "declining":
        alert = "watch"
        reason = f"Tension trending up ({msg.tension:.0%})."
    else:
        reason = f"Tension {msg.tension:.0%}, {trend}."

    ctx.storage.set("total_interventions", _intervention_count)

    verdict = SentimentVerdict(
        alert_level=alert, trend=trend, override_suggestion=override,
        reasoning=reason, confidence=confidence, tension_history=history[-5:],
    )
    await ctx.send(orchestrator_agent.address, verdict)


sentiment_agent.include(sentiment_protocol)

# ---------------------------------------------------------------------------
# Agent 3 — Coach (ASI:One)
# ---------------------------------------------------------------------------

coach_agent = _make_agent(
    "coach_agent", "agentviewar_coach_v3_2025", 8103,
    ["Coaching"], asi_one_model=ASI_MODELS["coach"],
)

COACHING_MATRIX = {
    ("slow", "low"):  "Increase pace slightly.",
    ("slow", "ok"):   "Good calm tone. Increase pace.",
    ("slow", "high"): "Breathe. Then increase pace.",
    ("ok",   "low"):  "Add a bit more energy.",
    ("ok",   "ok"):   "Great composure — keep this rhythm.",
    ("ok",   "high"): "Breathe, slow cadence.",
    ("fast", "low"):  "Slow down slightly.",
    ("fast", "ok"):   "Good energy. Slow down slightly.",
    ("fast", "high"): "Pause two seconds; breathe.",
}

_last_asi_coach = 0.0
_cached_coach: Optional[dict] = None


@coaching_protocol.on_message(model=MetricsMsg)
async def generate_coaching(ctx: Context, sender: str, msg: MetricsMsg):
    global _last_asi_coach, _cached_coach

    pb, tb = _buckets(msg.pace_wpm, msg.tension)
    model = ASI_MODELS["coach"]
    source = "rule_matrix"
    suggestion = COACHING_MATRIX.get((pb, tb), "Great composure — keep this rhythm.")
    question = "Can you tell me more about that?"

    now = time.time()
    if ASI_ONE_API_KEY and now - _last_asi_coach >= 5.0:
        _last_asi_coach = now
        resume_ctx = ""
        if _resume_skills:
            resume_ctx = f"Candidate resume mentions: {', '.join(_resume_skills[:6])}.\n"
        if _resume_experience:
            resume_ctx += f"Past work: {' | '.join(_resume_experience[:2])}.\n"

        stress_label = "calm" if msg.tension < 0.35 else ("elevated" if msg.tension < 0.65 else "high stress")
        talk_label = (
            "candidate dominating" if msg.talk_ratio > 0.75 else
            "candidate quiet" if msg.talk_ratio < 0.35 else
            "balanced"
        )
        silence_note = f" Silent for {int(msg.silence_s)}s." if msg.silence_s > 4 else ""

        prompt = (
            f"{resume_ctx}"
            f"State: {stress_label} ({msg.tension*100:.0f}%), {talk_label} (talk {msg.talk_ratio*100:.0f}%), "
            f"{msg.filler_count} fillers.{silence_note}\n"
            f"Recent candidate speech: \"{msg.recent_text[-400:]}\"\n\n"
            "You are advising the INTERVIEWER in real time. Output exactly two lines:\n"
            "SUGGESTION: <one specific, actionable tip for the interviewer — max 14 words. "
            "Examples: 'Ask them to clarify the trade-off they mentioned', 'Slow down — give 5s of silence', "
            "'Probe deeper on the metrics they cited'>\n"
            "QUESTION: <one substantive follow-up question to ask the candidate, grounded in what they JUST said "
            "or in their resume — max 22 words. Avoid generic 'tell me more' phrasings.>"
        )
        resp = await _asi_one(
            model,
            "You are an expert interview coach helping a hiring manager run a better interview. "
            "Suggestions go to the interviewer; questions get asked TO the candidate.",
            prompt,
            max_tokens=140,
        )
        if resp and "|" in resp:
            parts = resp.split("|")
            suggestion = parts[0].replace("SUGGESTION:", "").strip().strip("\"'")
            if len(parts) > 1:
                question = parts[1].replace("QUESTION:", "").strip().strip("\"'")
            source = "asi_one"
            _cached_coach = {"suggestion": suggestion, "question": question}
        elif resp:
            suggestion = resp[:80]
            source = "asi_one"
            _cached_coach = {"suggestion": suggestion, "question": question}
    elif _cached_coach:
        suggestion, question = _cached_coach["suggestion"], _cached_coach["question"]
        source = "asi_one_cached"

    if source == "asi_one":
        n = (ctx.storage.get("asi_one_calls") or 0) + 1
        ctx.storage.set("asi_one_calls", n)

    await ctx.send(orchestrator_agent.address, CoachSuggestion(
        suggestion=suggestion, next_question=question,
        source=source, pace_bucket=pb, tension_bucket=tb,
        model_used=model if source.startswith("asi") else "none",
    ))


coach_agent.include(coaching_protocol)

# ---------------------------------------------------------------------------
# Agent 4 — Candidate Profile (ASI:One)
# ---------------------------------------------------------------------------

profile_agent = _make_agent(
    "candidate_profile_agent", "agentviewar_profile_v3_2025", 8104,
    ["CandidateProfile"], asi_one_model=ASI_MODELS["profile"],
)

_resume_text = ""
_resume_skills: List[str] = []
_resume_experience: List[str] = []
_last_profile_time = 0.0

SKILL_KEYWORDS = [
    "python", "javascript", "react", "node", "sql", "aws", "docker",
    "kubernetes", "machine learning", "deep learning", "nlp", "ai",
    "tensorflow", "pytorch", "java", "c++", "go", "rust", "swift",
    "typescript", "graphql", "mongodb", "postgresql", "redis",
    "fetch.ai", "blockchain", "web3", "solidity", "agents",
    "fastapi", "flask", "django", "next.js", "vue",
]
EXPERIENCE_VERBS = [
    "worked", "built", "developed", "led", "managed",
    "designed", "implemented", "created", "engineer", "intern",
]


def _parse_resume(text: str) -> dict:
    lines = text.lower().split("\n")
    skills, exps = [], []
    for line in lines:
        line = line.strip()
        for kw in SKILL_KEYWORDS:
            if kw in line and kw not in skills:
                skills.append(kw)
        if any(v in line for v in EXPERIENCE_VERBS) and len(line) > 10:
            exps.append(line[:100])
    return {"skills": skills[:12], "experiences": exps[:6]}


@profile_protocol.on_message(model=MetricsMsg)
async def handle_profile(ctx: Context, sender: str, msg: MetricsMsg):
    global _last_profile_time
    now = time.time()

    if not _resume_text or now - _last_profile_time < 10.0:
        await ctx.send(orchestrator_agent.address, ProfileInsight(
            suggested_question="", reasoning="No resume" if not _resume_text else "Cooldown",
            relevance_score=0, resume_context="", model_used="none",
        ))
        return

    _last_profile_time = now
    model = ASI_MODELS["profile"]

    if ASI_ONE_API_KEY and _resume_skills:
        prompt = (
            f"Resume skills: {', '.join(_resume_skills[:8])}\n"
            f"Experience: {'; '.join(_resume_experience[:3])}\n"
            f"Candidate said: \"{msg.recent_text[-200:]}\"\n"
            "Generate ONE follow-up question (max 20 words) linking resume to speech.\n"
            "Format: QUESTION: <text> | REASON: <text>"
        )
        resp = await _asi_one(model, "Generate targeted interview questions from resumes.", prompt)
        if resp:
            question, reasoning = resp, ""
            if "|" in resp:
                parts = resp.split("|")
                question = parts[0].replace("QUESTION:", "").strip().strip("\"'")
                reasoning = parts[1].replace("REASON:", "").strip().strip("\"'") if len(parts) > 1 else ""
            n = (ctx.storage.get("questions_generated") or 0) + 1
            ctx.storage.set("questions_generated", n)
            await ctx.send(orchestrator_agent.address, ProfileInsight(
                suggested_question=question, reasoning=reasoning,
                relevance_score=0.85, resume_context=f"Skills: {', '.join(_resume_skills[:4])}",
                model_used=model,
            ))
            return

    # Fallback
    if _resume_skills:
        skill = _resume_skills[int(now) % len(_resume_skills)]
        await ctx.send(orchestrator_agent.address, ProfileInsight(
            suggested_question=f"Can you tell me about your experience with {skill}?",
            reasoning=f"Resume lists {skill}", relevance_score=0.6,
            resume_context=f"Skill: {skill}", model_used="none",
        ))
    else:
        await ctx.send(orchestrator_agent.address, ProfileInsight(
            suggested_question="", reasoning="No skills detected",
            relevance_score=0, resume_context="", model_used="none",
        ))


profile_agent.include(profile_protocol)

# ---------------------------------------------------------------------------
# Agent 5 — Memory (ctx.storage)
# ---------------------------------------------------------------------------

memory_agent = _make_agent(
    "memory_agent", "agentviewar_memory_v3_2025", 8105,
    ["SessionMemory"], persistence="ctx.storage",
)

_last_memory_query = 0.0
_session_readings: List[dict] = []


def _find_similar(storage, tension: float, pace: float, fillers: int) -> Optional[dict]:
    past = storage.get("past_sessions") or []
    best, best_d = None, float("inf")
    for s in past:
        d = math.sqrt(
            (s.get("avg_tension", 0.5) - tension) ** 2
            + ((s.get("avg_pace", 130) - pace) / 200) ** 2
            + ((s.get("avg_fillers", 5) - fillers) / 20) ** 2
        )
        if d < best_d:
            best, best_d = s, d
    if best and best_d < 0.5:
        return {
            "session_id": best.get("session_id", "unknown"),
            "what_worked": best.get("what_worked", "N/A"),
            "what_failed": best.get("what_failed", "N/A"),
            "approach": best.get("recommended_approach", "Standard coaching"),
            "similarity": max(0, 1.0 - best_d),
        }
    return None


@memory_protocol.on_message(model=MetricsMsg)
async def recall_patterns(ctx: Context, sender: str, msg: MetricsMsg):
    global _last_memory_query
    now = time.time()
    _session_readings.append({"t": now, "tension": msg.tension, "pace": msg.pace_wpm})

    empty = MemoryRecall(
        similar_session_id="", what_worked="", what_failed="",
        recommended_approach="", similarity_score=0,
    )

    if now - _last_memory_query < 8.0:
        await ctx.send(orchestrator_agent.address, empty)
        return

    _last_memory_query = now
    match = _find_similar(ctx.storage, msg.tension, msg.pace_wpm, msg.filler_count)

    if match:
        ctx.logger.info(f"Memory hit: {match['session_id']} ({match['similarity']:.0%})")
        await ctx.send(orchestrator_agent.address, MemoryRecall(
            similar_session_id=match["session_id"],
            what_worked=match["what_worked"], what_failed=match["what_failed"],
            recommended_approach=match["approach"], similarity_score=match["similarity"],
        ))
    else:
        await ctx.send(orchestrator_agent.address, empty)


memory_agent.include(memory_protocol)

# ---------------------------------------------------------------------------
# Agent 6 — Orchestrator (negotiation)
# ---------------------------------------------------------------------------

orchestrator_agent = _make_agent(
    "orchestrator_agent", "agentviewar_orchestrator_v3_2025", 8106,
    ["Orchestration"], negotiation=True,
)

_pending: Dict[str, object] = {}
_last_decision = 0.0


@orchestration_protocol.on_message(model=SentimentVerdict)
async def recv_sentiment(ctx: Context, sender: str, msg: SentimentVerdict):
    _pending["sentiment"] = msg
    await _try_decide(ctx)


@orchestration_protocol.on_message(model=CoachSuggestion)
async def recv_coach(ctx: Context, sender: str, msg: CoachSuggestion):
    _pending["coach"] = msg
    await _try_decide(ctx)


@orchestration_protocol.on_message(model=ProfileInsight)
async def recv_profile(ctx: Context, sender: str, msg: ProfileInsight):
    _pending["profile"] = msg
    await _try_decide(ctx)


@orchestration_protocol.on_message(model=MemoryRecall)
async def recv_memory(ctx: Context, sender: str, msg: MemoryRecall):
    _pending["memory"] = msg
    await _try_decide(ctx)


async def _try_decide(ctx: Context):
    global _last_decision
    if "sentiment" not in _pending or "coach" not in _pending:
        return
    now = time.time()
    if now - _last_decision < 1.5:
        return
    _last_decision = now

    sentiment: SentimentVerdict = _pending.pop("sentiment")
    coach: CoachSuggestion = _pending.pop("coach")
    profile: Optional[ProfileInsight] = _pending.pop("profile", None)
    memory: Optional[MemoryRecall] = _pending.pop("memory", None)

    neg_log = []
    contributions: dict = {}
    final_sug = coach.suggestion
    final_q = coach.next_question
    contributions["coach"] = {"suggestion": coach.suggestion, "source": coach.source, "model": coach.model_used}

    # Sentiment override
    if sentiment.alert_level in ("urgent", "intervene") and sentiment.confidence > 0.7:
        old = final_sug
        final_sug = sentiment.override_suggestion
        neg_log.append(f"OVERRIDE: Sentiment ({sentiment.alert_level}) overrode Coach. "
                       f"Was: \"{old}\" → Now: \"{final_sug}\". {sentiment.reasoning}")
    elif sentiment.alert_level == "watch":
        neg_log.append(f"WATCH: {sentiment.reasoning}")
    contributions["sentiment"] = {"alert": sentiment.alert_level, "trend": sentiment.trend}

    # Profile question adoption
    if profile and profile.suggested_question and profile.relevance_score > 0.6:
        old_q = final_q
        final_q = profile.suggested_question
        neg_log.append(f"PROFILE: Adopted resume question (relevance={profile.relevance_score:.0%}). "
                       f"Was: \"{old_q}\" → Now: \"{final_q}\"")
        contributions["profile"] = {"question": profile.suggested_question, "model": profile.model_used}

    # Memory recommendation
    if memory and memory.similarity_score > 0.5:
        neg_log.append(f"MEMORY: Similar to '{memory.similar_session_id}' "
                       f"({memory.similarity_score:.0%}). Rec: {memory.recommended_approach}")
        contributions["memory"] = {"session": memory.similar_session_id, "similarity": memory.similarity_score}
        if memory.similarity_score > 0.75 and sentiment.alert_level not in ("urgent", "intervene"):
            final_sug = memory.recommended_approach
            neg_log.append("MEMORY: High-match recommendation adopted.")

    summary = " | ".join(neg_log) if neg_log else "All agents agreed."
    n = (ctx.storage.get("decisions_made") or 0) + 1
    ctx.storage.set("decisions_made", n)
    ctx.logger.info(f"Decision #{n}: {summary}")

    snap = _last_metrics_snapshot or {}
    await ctx.send(broadcaster_agent.address, OrchestratorDecision(
        final_suggestion=final_sug, final_question=final_q,
        alert_level=sentiment.alert_level, trend=sentiment.trend,
        agent_contributions=contributions, negotiation_log=summary,
        pace_wpm=snap.get("pace_wpm", 0.0),
        tension=snap.get("tension", sentiment.tension_history[-1] if sentiment.tension_history else 0),
        filler_count=snap.get("filler_count", 0),
        pause_count=snap.get("pause_count", 0),
        talk_ratio=snap.get("talk_ratio", 0.0),
        silence_s=snap.get("silence_s", 0.0),
        last_utterance_ts=snap.get("last_utterance_ts", 0.0),
    ))


orchestrator_agent.include(orchestration_protocol)

# ---------------------------------------------------------------------------
# Agent 7 — Broadcaster
# ---------------------------------------------------------------------------

broadcaster_agent = _make_agent(
    "broadcaster_agent", "agentviewar_broadcaster_v3_2025", 8107,
    ["Orchestration"],
)


@broadcaster_agent.on_message(model=OrchestratorDecision)
async def broadcast(ctx: Context, sender: str, msg: OrchestratorDecision):
    payload = {
        "pace_wpm": msg.pace_wpm,
        "tension": msg.tension,
        "cue": msg.final_suggestion,
        "suggestions": [msg.final_suggestion],
        "next_questions": [msg.final_question],
        "trigger_rate_per_min": msg.filler_count,
        "pause_ratio": msg.pause_count,
        "talk_ratio": msg.talk_ratio,
        "silence_s": msg.silence_s,
        "last_utterance_ts": msg.last_utterance_ts,
        "alert_level": msg.alert_level,
        "trend": msg.trend,
        "agent_contributions": msg.agent_contributions,
        "negotiation_log": msg.negotiation_log,
        "source": "fetch_agent_bureau",
    }
    try:
        async with aiohttp.ClientSession() as s:
            async with s.post(
                f"{GATEWAY_URL}/internal/hud_update",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=3),
            ) as r:
                if r.status == 200:
                    n = (ctx.storage.get("broadcasts") or 0) + 1
                    ctx.storage.set("broadcasts", n)
    except Exception as e:
        ctx.logger.error(f"HUD delivery failed: {e}")


# ---------------------------------------------------------------------------
# Public API (called from gateway)
# ---------------------------------------------------------------------------

def load_resume(text: str) -> dict:
    global _resume_text, _resume_skills, _resume_experience
    _resume_text = text
    parsed = _parse_resume(text)
    _resume_skills = parsed["skills"]
    _resume_experience = parsed["experiences"]
    return parsed


def save_current_session(session_id: str, summary: dict):
    """Persist session to MemoryAgent's ctx.storage for future recall."""
    record = {
        "session_id": session_id,
        "timestamp": datetime.now().isoformat(),
        "avg_tension": summary.get("avg_tension", 0.5),
        "avg_pace": summary.get("avg_pace", 130),
        "avg_fillers": summary.get("avg_fillers", 0),
        "what_worked": summary.get("what_worked", "Standard coaching"),
        "what_failed": summary.get("what_failed", "N/A"),
        "recommended_approach": summary.get("recommended_approach", "Balanced coaching"),
    }
    past = memory_agent.storage.get("past_sessions") or []
    past.append(record)
    memory_agent.storage.set("past_sessions", past[-50:])


# ---------------------------------------------------------------------------
# Bureau — run all agents
# ---------------------------------------------------------------------------

def main():
    asi = "YES" if ASI_ONE_API_KEY else "NO (rule-based fallback)"
    past = len(memory_agent.storage.get("past_sessions") or [])

    print(f"""
╔══════════════════════════════════════════════════════╗
║       AgentViewAR — Fetch.ai Agent Pipeline          ║
╠══════════════════════════════════════════════════════╣
║  Agents:                                             ║
║    1. AnalysisAgent         InterviewAnalysis v2.0   ║
║    2. SentimentAgent        SentimentMonitoring v2.0 ║
║    3. CoachAgent            Coaching v2.0            ║
║    4. CandidateProfileAgent CandidateProfile v2.0   ║
║    5. MemoryAgent           SessionMemory v2.0       ║
║    6. OrchestratorAgent     Orchestration v2.0       ║
║    7. BroadcasterAgent      (HUD delivery)           ║
╠══════════════════════════════════════════════════════╣
║  ASI:One:    {asi:<40}║
║  Models:     coach={ASI_MODELS['coach']}, profile={ASI_MODELS['profile']:<14}║
║  Memory:     {past} past sessions in ctx.storage{' '*(21-len(str(past)))}║
║  Agentverse: {AGENTVERSE_URL:<40}║
╠══════════════════════════════════════════════════════╣
║  Fetch.ai:  Protocols · ctx.storage · Agentverse    ║
║  Patterns:  Autonomy · Negotiation · Memory          ║
╚══════════════════════════════════════════════════════╝
""")

    bureau = Bureau(port=8100, endpoint=["http://localhost:8100/submit"])
    for a in (analysis_agent, sentiment_agent, coach_agent,
              profile_agent, memory_agent, orchestrator_agent, broadcaster_agent):
        bureau.add(a)
    bureau.run()


if __name__ == "__main__":
    main()
