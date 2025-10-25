"""
TriggerWord Agent - Detects filler words and calculates trigger rates
Editable lexicon: ["um", "uh", "umm", "erm", "ah", "aah", "hmm", "like", "you know", ...]
"""
from collections import deque
from datetime import datetime, timedelta
from uagents import Agent, Context, Model


class TokenStream(Model):
    """Token stream from STT"""
    tokens: list
    timestamps: list
    transcript: str
    is_final: bool
    created_at: str


class TriggerMetrics(Model):
    """Trigger word metrics"""
    trigger_rate_per_min: float
    trigger_ratio: float
    total_triggers: int
    total_words: int
    recent_triggers: list
    created_at: str


# Create TriggerWord Agent
trigger_agent = Agent(
    name="trigger_agent",
    seed="recurte_trigger_seed_2024",
    port=8004,
    endpoint=["http://localhost:8004/submit"]
)

# Editable filler word lexicon
FILLER_LEXICON = {
    "um", "uh", "umm", "erm", "ah", "aah", "hmm",
    "like", "you know", "sort of", "kind of",
    "actually", "basically", "sorry"
}

# Rolling 60-second buffer
WINDOW_SECONDS = 60
trigger_buffer = deque(maxlen=500)  # (timestamp, word) tuples
word_buffer = deque(maxlen=1000)  # All words for ratio calculation


def detect_triggers(transcript: str) -> list:
    """
    Detect filler words in transcript
    Returns list of detected fillers
    """
    transcript_lower = transcript.lower()
    detected = []

    for filler in FILLER_LEXICON:
        # Handle multi-word fillers
        if " " in filler:
            if filler in transcript_lower:
                # Count occurrences
                count = transcript_lower.count(filler)
                detected.extend([filler] * count)
        else:
            # Split and check individual words
            words = transcript_lower.split()
            for word in words:
                # Remove punctuation
                clean_word = word.strip(".,!?;:")
                if clean_word == filler:
                    detected.append(filler)

    return detected


def compute_trigger_metrics() -> dict:
    """
    Compute trigger rate per minute and trigger ratio
    """
    now = datetime.now()
    cutoff = now - timedelta(seconds=WINDOW_SECONDS)

    # Filter to recent window
    recent_triggers = [t for t in trigger_buffer if t[0] > cutoff]
    recent_words = [w for w in word_buffer if w[0] > cutoff]

    total_triggers = len(recent_triggers)
    total_words = len(recent_words)

    # Calculate rate per minute
    if recent_triggers:
        duration_minutes = (now - recent_triggers[0][0]).total_seconds() / 60.0
        if duration_minutes < 0.01:
            duration_minutes = 0.01
        trigger_rate = total_triggers / duration_minutes
    else:
        trigger_rate = 0.0

    # Calculate ratio
    trigger_ratio = total_triggers / total_words if total_words > 0 else 0.0

    return {
        "trigger_rate_per_min": min(trigger_rate, 50.0),  # Cap at 50/min
        "trigger_ratio": min(trigger_ratio, 1.0),
        "total_triggers": total_triggers,
        "total_words": total_words,
        "recent_triggers": [t[1] for t in recent_triggers[-5:]]  # Last 5 triggers
    }


@trigger_agent.on_message(model=TokenStream)
async def handle_token_stream(ctx: Context, sender: str, msg: TokenStream):
    """
    Scan transcript for filler words
    """
    if not msg.is_final:
        return  # Only process final transcripts

    now = datetime.now()

    # Detect triggers in transcript
    detected_triggers = detect_triggers(msg.transcript)

    # Add triggers to buffer
    for trigger in detected_triggers:
        trigger_buffer.append((now, trigger))

    # Add all words to buffer
    words = msg.transcript.split()
    for word in words:
        word_buffer.append((now, word))

    # Compute and publish metrics
    metrics = compute_trigger_metrics()

    await ctx.send(
        ctx.agent.address,
        TriggerMetrics(
            trigger_rate_per_min=metrics["trigger_rate_per_min"],
            trigger_ratio=metrics["trigger_ratio"],
            total_triggers=metrics["total_triggers"],
            total_words=metrics["total_words"],
            recent_triggers=metrics["recent_triggers"],
            created_at=now.isoformat()
        )
    )

    if detected_triggers:
        ctx.logger.info(
            f"Triggers detected: {detected_triggers} | "
            f"Rate: {metrics['trigger_rate_per_min']:.1f}/min | "
            f"Ratio: {metrics['trigger_ratio']:.2%}"
        )


@trigger_agent.on_interval(period=3.0)
async def periodic_metrics_update(ctx: Context):
    """
    Publish metrics periodically even without new triggers
    """
    if len(word_buffer) > 0:
        metrics = compute_trigger_metrics()

        await ctx.send(
            ctx.agent.address,
            TriggerMetrics(
                trigger_rate_per_min=metrics["trigger_rate_per_min"],
                trigger_ratio=metrics["trigger_ratio"],
                total_triggers=metrics["total_triggers"],
                total_words=metrics["total_words"],
                recent_triggers=metrics["recent_triggers"],
                created_at=datetime.now().isoformat()
            )
        )


if __name__ == "__main__":
    trigger_agent.run()
