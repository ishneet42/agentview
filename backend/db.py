"""
Postgres persistence layer.

Connection pool initialized on app startup. All writes are fire-and-forget
from the live audio/HUD path — DB latency must never block real-time delivery.

Set DATABASE_URL to enable persistence:
  postgres://user:pass@host/db?sslmode=require    (Neon / Supabase format)

If DATABASE_URL is unset, db.is_enabled() returns False and all helpers
become no-ops. This keeps local dev frictionless.
"""

import json
import logging
import os
from typing import Any, Optional

import asyncpg

log = logging.getLogger("db")

_pool: Optional[asyncpg.Pool] = None


def is_enabled() -> bool:
    return _pool is not None


async def init() -> None:
    """Create the connection pool and apply schema. Safe to call once at startup."""
    global _pool
    dsn = os.getenv("DATABASE_URL", "").strip()
    if not dsn:
        log.warning("DATABASE_URL not set — persistence disabled (in-memory only)")
        return

    try:
        _pool = await asyncpg.create_pool(dsn=dsn, min_size=1, max_size=5, timeout=10)
    except Exception as e:
        log.error(f"DB pool init failed: {e} — running without persistence")
        _pool = None
        return

    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    try:
        with open(schema_path, "r") as f:
            schema = f.read()
        async with _pool.acquire() as conn:
            await conn.execute(schema)
        log.info("DB ready (Postgres pool open, schema applied)")
    except Exception as e:
        log.error(f"Schema init failed: {e}")


async def close() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


# ---------------------------------------------------------------------------
# Writes — all fail-soft. Never let a DB hiccup take down the live pipeline.
# ---------------------------------------------------------------------------

async def create_session(sid: str) -> None:
    if not _pool:
        return
    try:
        async with _pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO sessions(id) VALUES($1) ON CONFLICT (id) DO NOTHING",
                sid,
            )
    except Exception as e:
        log.error(f"create_session({sid}) failed: {e}")


async def attach_resume(sid: str, text: str) -> None:
    if not _pool:
        return
    try:
        async with _pool.acquire() as conn:
            await conn.execute(
                "UPDATE sessions SET resume_text = $2 WHERE id = $1", sid, text,
            )
    except Exception as e:
        log.error(f"attach_resume failed: {e}")


async def compute_summary(sid: str) -> dict:
    """Aggregate transcript + HUD stats into a final summary blob."""
    if not _pool:
        return {}
    try:
        async with _pool.acquire() as conn:
            t = await conn.fetchrow(
                """SELECT COUNT(*)::int AS turns,
                          COALESCE(SUM(word_count), 0)::int AS total_words,
                          COALESCE(SUM(duration_s), 0)::float AS speaking_s,
                          MIN(ts) AS first_ts, MAX(ts) AS last_ts
                   FROM transcripts WHERE session_id = $1""",
                sid,
            )
            h = await conn.fetchrow(
                """SELECT AVG(pace_wpm)::float AS avg_pace,
                          AVG(tension)::float AS avg_tension,
                          MAX(tension)::float AS peak_tension,
                          COUNT(*) FILTER (WHERE alert_level IN ('intervene','urgent'))::int AS alerts
                   FROM hud_events WHERE session_id = $1""",
                sid,
            )
            return {
                "turns": t["turns"],
                "total_words": t["total_words"],
                "speaking_seconds": round(t["speaking_s"], 2),
                "duration_seconds": (
                    (t["last_ts"] - t["first_ts"]).total_seconds()
                    if t["first_ts"] and t["last_ts"] else 0
                ),
                "avg_pace_wpm": round(h["avg_pace"], 1) if h["avg_pace"] else None,
                "avg_tension": round(h["avg_tension"], 3) if h["avg_tension"] else None,
                "peak_tension": round(h["peak_tension"], 3) if h["peak_tension"] else None,
                "alert_events": h["alerts"],
            }
    except Exception as e:
        log.error(f"compute_summary failed: {e}")
        return {}


async def end_session(sid: str, summary: Optional[dict] = None) -> None:
    if not _pool:
        return
    try:
        async with _pool.acquire() as conn:
            await conn.execute(
                "UPDATE sessions SET ended_at = NOW(), summary = $2::jsonb WHERE id = $1",
                sid,
                json.dumps(summary or {}),
            )
    except Exception as e:
        log.error(f"end_session({sid}) failed: {e}")


async def merge_summary(sid: str, patch: dict) -> None:
    """Merge `patch` into sessions.summary jsonb (existing keys are overwritten)."""
    if not _pool:
        return
    try:
        async with _pool.acquire() as conn:
            await conn.execute(
                """UPDATE sessions
                   SET summary = COALESCE(summary, '{}'::jsonb) || $2::jsonb
                   WHERE id = $1""",
                sid, json.dumps(patch),
            )
    except Exception as e:
        log.error(f"merge_summary failed: {e}")


async def insert_transcript(sid: str, elapsed_s: float, text: str,
                            word_count: int, duration_s: Optional[float]) -> None:
    if not _pool:
        return
    try:
        async with _pool.acquire() as conn:
            await conn.execute(
                """INSERT INTO transcripts(session_id, elapsed_s, text, word_count, duration_s)
                   VALUES($1, $2, $3, $4, $5)""",
                sid, elapsed_s, text, word_count, duration_s,
            )
    except Exception as e:
        log.error(f"insert_transcript failed: {e}")


async def insert_hud_event(sid: str, payload: dict) -> None:
    if not _pool:
        return
    try:
        async with _pool.acquire() as conn:
            await conn.execute(
                """INSERT INTO hud_events
                       (session_id, pace_wpm, tension, alert_level, trend, cue, source, payload)
                   VALUES($1, $2, $3, $4, $5, $6, $7, $8::jsonb)""",
                sid,
                _num(payload.get("pace_wpm")),
                _num(payload.get("tension")),
                payload.get("alert_level"),
                payload.get("trend"),
                payload.get("cue"),
                payload.get("source"),
                json.dumps(payload),
            )
    except Exception as e:
        log.error(f"insert_hud_event failed: {e}")


def _num(v: Any) -> Optional[float]:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Reads (for the review page)
# ---------------------------------------------------------------------------

async def get_session(sid: str) -> Optional[dict]:
    if not _pool:
        return None
    try:
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, created_at, ended_at, summary FROM sessions WHERE id = $1",
                sid,
            )
            if not row:
                return None
            return {
                "id": row["id"],
                "created_at": row["created_at"].isoformat(),
                "ended_at": row["ended_at"].isoformat() if row["ended_at"] else None,
                "summary": row["summary"] or {},
            }
    except Exception as e:
        log.error(f"get_session failed: {e}")
        return None


async def get_transcripts(sid: str) -> list:
    if not _pool:
        return []
    try:
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT elapsed_s, text, word_count, duration_s, ts
                   FROM transcripts WHERE session_id = $1 ORDER BY ts ASC""",
                sid,
            )
            return [
                {
                    "elapsed_s": r["elapsed_s"],
                    "text": r["text"],
                    "word_count": r["word_count"],
                    "duration_s": r["duration_s"],
                    "ts": r["ts"].isoformat(),
                }
                for r in rows
            ]
    except Exception as e:
        log.error(f"get_transcripts failed: {e}")
        return []


async def get_hud_events(sid: str) -> list:
    if not _pool:
        return []
    try:
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT ts, pace_wpm, tension, alert_level, trend, cue, source, payload
                   FROM hud_events WHERE session_id = $1 ORDER BY ts ASC""",
                sid,
            )
            return [
                {
                    "ts": r["ts"].isoformat(),
                    "pace_wpm": r["pace_wpm"],
                    "tension": r["tension"],
                    "alert_level": r["alert_level"],
                    "trend": r["trend"],
                    "cue": r["cue"],
                    "source": r["source"],
                    "payload": r["payload"],
                }
                for r in rows
            ]
    except Exception as e:
        log.error(f"get_hud_events failed: {e}")
        return []


async def fetch_completed_with_summary(limit: int = 100) -> list:
    """All ended sessions + their summary jsonb. For the interviewer scorecard."""
    if not _pool:
        return []
    try:
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT id, created_at, ended_at, summary
                   FROM sessions
                   WHERE ended_at IS NOT NULL
                   ORDER BY created_at DESC
                   LIMIT $1""",
                limit,
            )
            return [
                {
                    "id": r["id"],
                    "created_at": r["created_at"].isoformat(),
                    "ended_at": r["ended_at"].isoformat(),
                    "duration_s": (r["ended_at"] - r["created_at"]).total_seconds(),
                    "summary": r["summary"] or {},
                }
                for r in rows
            ]
    except Exception as e:
        log.error(f"fetch_completed_with_summary failed: {e}")
        return []


async def list_sessions(limit: int = 50) -> list:
    if not _pool:
        return []
    try:
        async with _pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT s.id, s.created_at, s.ended_at,
                          (SELECT COUNT(*) FROM transcripts t WHERE t.session_id = s.id) AS turn_count
                   FROM sessions s
                   ORDER BY s.created_at DESC
                   LIMIT $1""",
                limit,
            )
            return [
                {
                    "id": r["id"],
                    "created_at": r["created_at"].isoformat(),
                    "ended_at": r["ended_at"].isoformat() if r["ended_at"] else None,
                    "turn_count": r["turn_count"],
                }
                for r in rows
            ]
    except Exception as e:
        log.error(f"list_sessions failed: {e}")
        return []
