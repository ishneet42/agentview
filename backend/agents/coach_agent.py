"""
Coach Agent - AI-powered coaching cue generation using ASI:One
Generates personalized coaching based on Pace & Tension metrics
Falls back to rule-based 3×3 matrix if ASI unavailable
"""
import time
import os
import aiohttp
from uagents import Agent, Context, Model


class TensionScore(Model):
    """Tension score from Tension Agent"""
    tension: float
    pace_wpm: float
    pause_ratio: float
    trigger_rate_per_min: float
    loudness_var: float
    pitch_instability: float
    components: dict
    created_at: str


class CoachingCue(Model):
    """Coaching cue output"""
    cue: str
    pace_bucket: str
    tension_bucket: str
    pace_wpm: float
    tension: float
    created_at: str


# Create Coach Agent
coach_agent = Agent(
    name="coach_agent",
    seed="recurte_coach_seed_2024",
    port=8006,
    endpoint=["http://localhost:8006/submit"]
)

# Pace buckets (WPM)
PACE_SLOW_THRESHOLD = 105
PACE_FAST_THRESHOLD = 155

# Tension buckets
TENSION_LOW_THRESHOLD = 0.30
TENSION_OK_LOWER = 0.35
TENSION_OK_UPPER = 0.60
TENSION_HIGH_THRESHOLD = 0.65

# Cooldown (seconds)
CUE_COOLDOWN_SECONDS = 2.5

# 3×3 Coaching Matrix (≤12 words each)
COACHING_MATRIX = {
    # Pace: slow (<105 WPM)
    ("slow", "low"): [
        "Increase pace slightly.",
        "Speed up a bit.",
        "Pick up the tempo."
    ],
    ("slow", "ok"): [
        "Good calm tone. Increase pace.",
        "Steady composure. Speed up slightly.",
        "Maintain calm, add pace."
    ],
    ("slow", "high"): [
        "Breathe. Then increase pace.",
        "Relax first, then speed up.",
        "Calm down, then pick up tempo."
    ],

    # Pace: ok (105-155 WPM)
    ("ok", "low"): [
        "Add a bit more energy.",
        "Great pace. Boost energy slightly.",
        "Perfect speed. Add enthusiasm."
    ],
    ("ok", "ok"): [
        "Great composure—keep this rhythm.",
        "Perfect balance. Maintain this.",
        "Excellent pace and tone.",
        "Keep this steady flow."
    ],
    ("ok", "high"): [
        "Breathe, slow cadence.",
        "Good pace. Calm your tone.",
        "Maintain speed, reduce tension."
    ],

    # Pace: fast (>155 WPM)
    ("fast", "low"): [
        "Slow down slightly.",
        "Reduce pace a bit.",
        "Take your time more."
    ],
    ("fast", "ok"): [
        "Good energy. Slow down slightly.",
        "Great tone. Reduce pace.",
        "Energized well. Take pauses."
    ],
    ("fast", "high"): [
        "Pause two seconds; breathe.",
        "Stop. Take a deep breath.",
        "Slow down and breathe deeply.",
        "Pause. Calm yourself."
    ]
}

# ASI:One Configuration
ASI_ONE_API_KEY = os.getenv("ASI_ONE_API_KEY", "")
ASI_ONE_ENDPOINT = "https://api.asi1.ai/v1/chat/completions"
USE_ASI_ONE = bool(ASI_ONE_API_KEY)  # Enable if API key is set

# State
last_cue_time = 0
last_cue = ""
cue_index = {}  # Track rotation within each bucket


async def generate_asi_cue(pace_wpm: float, tension: float, pace_bucket: str, tension_bucket: str) -> str:
    """
    Generate coaching cue using ASI:One AI
    Returns AI-generated cue or None if failed
    """
    if not USE_ASI_ONE:
        return None

    try:
        prompt = f"""You are a public speaking coach providing real-time feedback during a presentation.

Current Metrics:
- Speaking Pace: {pace_wpm:.0f} WPM (ideal: 120-140 WPM)
- Tension Level: {tension:.2f} (0=calm, 1=very tense)
- Pace Status: {pace_bucket}
- Tension Status: {tension_bucket}

Provide a concise coaching cue (maximum 10 words) to help the speaker improve right now. Be direct, actionable, and supportive.

Examples of good cues:
- "Slow down—pause between sentences."
- "Great pace. Relax your shoulders."
- "Breathe deeply. Lower your pitch."

Your cue:"""

        payload = {
            "model": "asi1-mini",
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 30,
            "temperature": 0.7
        }

        headers = {
            "Authorization": f"Bearer {ASI_ONE_API_KEY}",
            "Content-Type": "application/json"
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(ASI_ONE_ENDPOINT, json=payload, headers=headers, timeout=aiohttp.ClientTimeout(total=3)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    cue = data["choices"][0]["message"]["content"].strip()
                    # Ensure it's short
                    words = cue.split()
                    if len(words) > 12:
                        cue = " ".join(words[:12])
                    return cue
                else:
                    return None

    except Exception as e:
        print(f"ASI:One error: {e}")
        return None


def get_pace_bucket(pace_wpm: float) -> str:
    """Classify pace into slow/ok/fast"""
    if pace_wpm < PACE_SLOW_THRESHOLD:
        return "slow"
    elif pace_wpm > PACE_FAST_THRESHOLD:
        return "fast"
    else:
        return "ok"


def get_tension_bucket(tension: float) -> str:
    """Classify tension into low/ok/high"""
    if tension < TENSION_LOW_THRESHOLD:
        return "low"
    elif TENSION_OK_LOWER <= tension <= TENSION_OK_UPPER:
        return "ok"
    elif tension > TENSION_HIGH_THRESHOLD:
        return "high"
    else:
        # Between 0.30-0.35 or 0.60-0.65 → map to "ok"
        return "ok"


def select_cue(pace_bucket: str, tension_bucket: str) -> str:
    """
    Select coaching cue from matrix with variety rotation
    """
    key = (pace_bucket, tension_bucket)
    options = COACHING_MATRIX.get(key, COACHING_MATRIX[("ok", "ok")])

    # Rotate through options for variety
    if key not in cue_index:
        cue_index[key] = 0

    cue = options[cue_index[key] % len(options)]
    cue_index[key] += 1

    return cue


@coach_agent.on_message(model=TensionScore)
async def handle_tension_score(ctx: Context, sender: str, msg: TensionScore):
    """
    Generate coaching cue based on tension score
    Uses ASI:One AI if available, falls back to rule-based matrix
    """
    global last_cue_time, last_cue

    # Check cooldown
    current_time = time.time()
    if current_time - last_cue_time < CUE_COOLDOWN_SECONDS:
        return  # Still in cooldown

    # Classify metrics
    pace_bucket = get_pace_bucket(msg.pace_wpm)
    tension_bucket = get_tension_bucket(msg.tension)

    # Try ASI:One first, fall back to rule-based
    cue = None
    if USE_ASI_ONE:
        ctx.logger.info("Generating cue with ASI:One...")
        cue = await generate_asi_cue(msg.pace_wpm, msg.tension, pace_bucket, tension_bucket)
        if cue:
            ctx.logger.info(f"✓ ASI:One cue: {cue}")

    # Fallback to rule-based matrix
    if not cue:
        if USE_ASI_ONE:
            ctx.logger.warning("ASI:One failed, using rule-based fallback")
        cue = select_cue(pace_bucket, tension_bucket)

    # Avoid repeating same cue
    if cue == last_cue and time.time() - last_cue_time < 10.0:
        # Try next option (rule-based only)
        key = (pace_bucket, tension_bucket)
        options = COACHING_MATRIX.get(key, COACHING_MATRIX[("ok", "ok")])
        if len(options) > 1:
            cue_index[key] = (cue_index.get(key, 0) + 1) % len(options)
            cue = select_cue(pace_bucket, tension_bucket)

    # Update state
    last_cue_time = current_time
    last_cue = cue

    # Publish coaching cue
    await ctx.send(
        ctx.agent.address,
        CoachingCue(
            cue=cue,
            pace_bucket=pace_bucket,
            tension_bucket=tension_bucket,
            pace_wpm=msg.pace_wpm,
            tension=msg.tension,
            created_at=msg.created_at
        )
    )

    ctx.logger.info(
        f"CUE [{pace_bucket}/{tension_bucket}]: \"{cue}\" | "
        f"Pace: {msg.pace_wpm:.1f} | Tension: {msg.tension:.2f}"
    )


if __name__ == "__main__":
    coach_agent.run()
