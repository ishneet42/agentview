"""
Feature Agent - Computes rolling 60s window metrics
Outputs: pace_wpm, pause_ratio, loudness_var, pitch_instability
"""
import numpy as np
import librosa
from collections import deque
from datetime import datetime, timedelta
from uagents import Agent, Context, Model
from typing import Optional


class TokenStream(Model):
    """Token stream from STT"""
    tokens: list
    timestamps: list
    transcript: str
    is_final: bool
    created_at: str


class AudioMetrics(Model):
    """Raw audio metrics"""
    rms: float
    pitch: Optional[float]
    timestamp: str


class Features(Model):
    """Computed features"""
    pace_wpm: float
    pause_ratio: float
    loudness_var: float
    pitch_instability: float
    created_at: str


# Create Feature Agent
feature_agent = Agent(
    name="feature_agent",
    seed="recurte_feature_seed_2024",
    port=8003,
    endpoint=["http://localhost:8003/submit"]
)

# Rolling 60-second buffers (in-memory only)
WINDOW_SECONDS = 60

token_buffer = deque(maxlen=1000)  # Token timestamps
audio_metrics_buffer = deque(maxlen=600)  # Audio metrics (10/sec estimate)


def compute_pace_wpm(token_times: list) -> float:
    """
    Compute words per minute from token timestamps
    """
    if len(token_times) < 2:
        return 0.0

    # Count tokens in last 60 seconds
    now = datetime.now()
    cutoff = now - timedelta(seconds=WINDOW_SECONDS)

    recent_tokens = [t for t in token_times if t > cutoff]

    if len(recent_tokens) < 2:
        return 0.0

    # Calculate duration
    duration_minutes = (recent_tokens[-1] - recent_tokens[0]).total_seconds() / 60.0

    if duration_minutes < 0.01:  # Avoid division by zero
        return 0.0

    # WPM = token count / duration (assuming ~1 token per word)
    wpm = len(recent_tokens) / duration_minutes

    return min(wpm, 300.0)  # Cap at 300 WPM


def compute_pause_ratio(token_times: list) -> float:
    """
    Compute ratio of silence to total time
    """
    if len(token_times) < 2:
        return 0.0

    # Calculate gaps between tokens
    gaps = []
    for i in range(1, len(token_times)):
        gap = (token_times[i] - token_times[i-1]).total_seconds()
        if gap > 0.3:  # Consider gaps > 300ms as pauses
            gaps.append(gap)

    if not gaps:
        return 0.0

    total_pause_time = sum(gaps)
    total_time = (token_times[-1] - token_times[0]).total_seconds()

    if total_time < 0.01:
        return 0.0

    return min(total_pause_time / total_time, 1.0)


def compute_loudness_var(metrics: list) -> float:
    """
    Compute normalized variance in RMS loudness
    """
    if len(metrics) < 5:
        return 0.0

    rms_values = [m["rms"] for m in metrics]

    if not rms_values:
        return 0.0

    variance = np.var(rms_values)

    # Normalize to [0, 1] range (empirical scaling)
    normalized = min(variance * 100.0, 1.0)

    return normalized


def compute_pitch_instability(metrics: list) -> float:
    """
    Compute pitch variance (optional)
    """
    if len(metrics) < 5:
        return 0.0

    pitch_values = [m["pitch"] for m in metrics if m["pitch"] is not None]

    if len(pitch_values) < 5:
        return 0.0

    # Calculate coefficient of variation
    mean_pitch = np.mean(pitch_values)
    std_pitch = np.std(pitch_values)

    if mean_pitch < 1.0:
        return 0.0

    cv = std_pitch / mean_pitch

    # Normalize to [0, 1]
    normalized = min(cv * 2.0, 1.0)

    return normalized


@feature_agent.on_message(model=TokenStream)
async def handle_token_stream(ctx: Context, sender: str, msg: TokenStream):
    """
    Process incoming token stream and update buffers
    """
    if not msg.is_final:
        return  # Only process final transcripts

    # Add tokens to buffer with current timestamp
    now = datetime.now()
    for _ in msg.tokens:
        token_buffer.append(now)

    # Compute features every few tokens
    if len(token_buffer) % 5 == 0:
        await compute_and_publish_features(ctx)


@feature_agent.on_interval(period=2.0)
async def periodic_feature_computation(ctx: Context):
    """
    Compute features periodically even without new tokens
    """
    if len(token_buffer) > 0:
        await compute_and_publish_features(ctx)


async def compute_and_publish_features(ctx: Context):
    """
    Compute all features and publish
    """
    # Filter buffers to 60-second window
    now = datetime.now()
    cutoff = now - timedelta(seconds=WINDOW_SECONDS)

    recent_tokens = [t for t in token_buffer if t > cutoff]
    recent_metrics = [m for m in audio_metrics_buffer if datetime.fromisoformat(m["timestamp"]) > cutoff]

    # Compute features
    pace_wpm = compute_pace_wpm(recent_tokens)
    pause_ratio = compute_pause_ratio(recent_tokens)
    loudness_var = compute_loudness_var(recent_metrics)
    pitch_instability = compute_pitch_instability(recent_metrics)

    # Publish features
    await ctx.send(
        ctx.agent.address,
        Features(
            pace_wpm=pace_wpm,
            pause_ratio=pause_ratio,
            loudness_var=loudness_var,
            pitch_instability=pitch_instability,
            created_at=now.isoformat()
        )
    )

    ctx.logger.info(
        f"Features: pace={pace_wpm:.1f} WPM, pause={pause_ratio:.2f}, "
        f"loudness_var={loudness_var:.2f}, pitch_var={pitch_instability:.2f}"
    )


@feature_agent.on_message(model=AudioMetrics)
async def handle_audio_metrics(ctx: Context, sender: str, msg: AudioMetrics):
    """
    Store audio metrics for variance computation
    """
    audio_metrics_buffer.append({
        "rms": msg.rms,
        "pitch": msg.pitch,
        "timestamp": msg.timestamp
    })


if __name__ == "__main__":
    feature_agent.run()
