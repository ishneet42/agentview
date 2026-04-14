-- AgentViewAR persistence schema.
-- Designed for Postgres (Neon, Supabase, RDS, etc.).
-- Idempotent: safe to run on every startup.

CREATE TABLE IF NOT EXISTS sessions (
    id            TEXT PRIMARY KEY,            -- 6-char session code (uppercase)
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at      TIMESTAMPTZ,
    interviewer   TEXT,                        -- placeholder for when we add per-user auth
    resume_text   TEXT,
    summary       JSONB                        -- final aggregate metrics, populated on /end
);

CREATE TABLE IF NOT EXISTS transcripts (
    id            BIGSERIAL PRIMARY KEY,
    session_id    TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    ts            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    elapsed_s     DOUBLE PRECISION NOT NULL,   -- seconds since session start
    text          TEXT NOT NULL,
    word_count    INTEGER NOT NULL DEFAULT 0,
    duration_s    DOUBLE PRECISION
);
CREATE INDEX IF NOT EXISTS transcripts_session_ts ON transcripts(session_id, ts);

CREATE TABLE IF NOT EXISTS hud_events (
    id            BIGSERIAL PRIMARY KEY,
    session_id    TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    ts            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    pace_wpm      DOUBLE PRECISION,
    tension       DOUBLE PRECISION,
    alert_level   TEXT,
    trend         TEXT,
    cue           TEXT,
    source        TEXT,
    payload       JSONB NOT NULL                -- full HUD update for replay
);
CREATE INDEX IF NOT EXISTS hud_events_session_ts ON hud_events(session_id, ts);
