"""
Tension Scorer Agent (ProsodyLite)
Combines features into tension score [0,1] using sigmoid over weighted terms
No LLMs - pure rule-based scoring
"""
import math
from uagents import Agent, Context, Model


class Features(Model):
    """Features from Feature Agent"""
    pace_wpm: float
    pause_ratio: float
    loudness_var: float
    pitch_instability: float
    created_at: str


class TriggerMetrics(Model):
    """Trigger metrics from TriggerWord Agent"""
    trigger_rate_per_min: float
    trigger_ratio: float
    total_triggers: int
    total_words: int
    recent_triggers: list
    created_at: str


class TensionScore(Model):
    """Computed tension score"""
    tension: float
    pace_wpm: float
    pause_ratio: float
    trigger_rate_per_min: float
    loudness_var: float
    pitch_instability: float
    components: dict
    created_at: str


# Create Tension Agent
tension_agent = Agent(
    name="tension_agent",
    seed="recurte_tension_seed_2024",
    port=8005,
    endpoint=["http://localhost:8005/submit"]
)

# Scoring weights and targets
TARGET_PACE_WPM = 130.0
MAX_TRIGGER_RATE = 20.0

WEIGHTS = {
    "pace_deviation": 0.30,
    "pause_ratio": 0.25,
    "trigger_rate": 0.25,
    "loudness_var": 0.15,
    "pitch_instability": 0.05
}

# Global state - latest metrics
latest_features = None
latest_triggers = None


def sigmoid(x: float) -> float:
    """Sigmoid function to map to [0, 1]"""
    return 1.0 / (1.0 + math.exp(-x))


def compute_tension_score(features: Features, triggers: TriggerMetrics) -> dict:
    """
    Compute tension score from features and triggers
    Returns score in [0, 1] and component breakdown
    """
    # 1. Pace deviation (normalized around 130 WPM target)
    pace_deviation = abs(features.pace_wpm - TARGET_PACE_WPM) / TARGET_PACE_WPM
    pace_component = min(pace_deviation, 1.0)

    # 2. Pause ratio (already [0, 1])
    pause_component = features.pause_ratio

    # 3. Trigger rate (capped at 20/min, normalized)
    trigger_rate_norm = min(triggers.trigger_rate_per_min / MAX_TRIGGER_RATE, 1.0)
    trigger_component = trigger_rate_norm

    # 4. Loudness variance (already [0, 1])
    loudness_component = features.loudness_var

    # 5. Pitch instability (optional, already [0, 1])
    pitch_component = features.pitch_instability

    # Weighted sum
    weighted_sum = (
        WEIGHTS["pace_deviation"] * pace_component +
        WEIGHTS["pause_ratio"] * pause_component +
        WEIGHTS["trigger_rate"] * trigger_component +
        WEIGHTS["loudness_var"] * loudness_component +
        WEIGHTS["pitch_instability"] * pitch_component
    )

    # Apply sigmoid to smooth to [0, 1]
    # Map weighted_sum (0 to ~1) to sigmoid input (-3 to +3)
    sigmoid_input = (weighted_sum - 0.5) * 6.0
    tension = sigmoid(sigmoid_input)

    # Component breakdown
    components = {
        "pace_deviation": pace_component,
        "pause_ratio": pause_component,
        "trigger_rate": trigger_component,
        "loudness_var": loudness_component,
        "pitch_instability": pitch_component,
        "weighted_sum": weighted_sum
    }

    return {
        "tension": tension,
        "components": components
    }


@tension_agent.on_message(model=Features)
async def handle_features(ctx: Context, sender: str, msg: Features):
    """
    Store latest features
    """
    global latest_features
    latest_features = msg

    # Compute if we have both features and triggers
    if latest_triggers:
        await compute_and_publish_tension(ctx)


@tension_agent.on_message(model=TriggerMetrics)
async def handle_triggers(ctx: Context, sender: str, msg: TriggerMetrics):
    """
    Store latest trigger metrics
    """
    global latest_triggers
    latest_triggers = msg

    # Compute if we have both features and triggers
    if latest_features:
        await compute_and_publish_tension(ctx)


async def compute_and_publish_tension(ctx: Context):
    """
    Compute tension score and publish
    """
    if not latest_features or not latest_triggers:
        return

    result = compute_tension_score(latest_features, latest_triggers)

    await ctx.send(
        ctx.agent.address,
        TensionScore(
            tension=result["tension"],
            pace_wpm=latest_features.pace_wpm,
            pause_ratio=latest_features.pause_ratio,
            trigger_rate_per_min=latest_triggers.trigger_rate_per_min,
            loudness_var=latest_features.loudness_var,
            pitch_instability=latest_features.pitch_instability,
            components=result["components"],
            created_at=latest_features.created_at
        )
    )

    ctx.logger.info(
        f"TENSION: {result['tension']:.2f} | "
        f"Pace: {latest_features.pace_wpm:.1f} WPM | "
        f"Triggers: {latest_triggers.trigger_rate_per_min:.1f}/min"
    )


if __name__ == "__main__":
    tension_agent.run()
