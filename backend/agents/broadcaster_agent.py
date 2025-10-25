"""
Broadcaster Agent - Merges latest metrics and pushes to gateway
Sends to both Quest HUD and Warp terminal
"""
import aiohttp
from uagents import Agent, Context, Model
from typing import Optional


class TensionScore(Model):
    """From Tension Agent"""
    tension: float
    pace_wpm: float
    pause_ratio: float
    trigger_rate_per_min: float
    loudness_var: float
    pitch_instability: float
    components: dict
    created_at: str


class CoachingCue(Model):
    """From Coach Agent"""
    cue: str
    pace_bucket: str
    tension_bucket: str
    pace_wpm: float
    tension: float
    created_at: str


# Create Broadcaster Agent
broadcaster_agent = Agent(
    name="broadcaster_agent",
    seed="recurte_broadcaster_seed_2024",
    port=8007,
    endpoint=["http://localhost:8007/submit"]
)

GATEWAY_URL = "http://localhost:8000"

# State
latest_tension: Optional[TensionScore] = None
latest_cue: Optional[CoachingCue] = None


@broadcaster_agent.on_message(model=TensionScore)
async def handle_tension_score(ctx: Context, sender: str, msg: TensionScore):
    """
    Store latest tension score
    """
    global latest_tension
    latest_tension = msg

    # Broadcast if we have all data
    await broadcast_hud_update(ctx)


@broadcaster_agent.on_message(model=CoachingCue)
async def handle_coaching_cue(ctx: Context, sender: str, msg: CoachingCue):
    """
    Store latest coaching cue
    """
    global latest_cue
    latest_cue = msg

    # Broadcast if we have all data
    await broadcast_hud_update(ctx)


async def broadcast_hud_update(ctx: Context):
    """
    Merge latest data and push to gateway
    """
    if not latest_tension:
        return

    # Use latest cue or default
    cue_text = latest_cue.cue if latest_cue else "Starting session..."

    # Prepare HUD update payload
    hud_data = {
        "pace_wpm": latest_tension.pace_wpm,
        "tension": latest_tension.tension,
        "cue": cue_text,
        "pause_ratio": latest_tension.pause_ratio,
        "trigger_rate_per_min": latest_tension.trigger_rate_per_min,
        "loudness_var": latest_tension.loudness_var,
        "pitch_instability": latest_tension.pitch_instability
    }

    # Send to gateway
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{GATEWAY_URL}/internal/hud_update",
                json=hud_data
            ) as resp:
                if resp.status == 200:
                    ctx.logger.info(
                        f"HUD → Pace: {hud_data['pace_wpm']:.1f} WPM | "
                        f"Tension: {hud_data['tension']:.2f} | "
                        f"Cue: \"{cue_text}\""
                    )
                else:
                    ctx.logger.error(f"Gateway returned {resp.status}")

    except Exception as e:
        ctx.logger.error(f"Failed to send HUD update: {e}")


@broadcaster_agent.on_interval(period=1.5)
async def periodic_broadcast(ctx: Context):
    """
    Broadcast updates periodically (~1.5s interval)
    """
    if latest_tension:
        await broadcast_hud_update(ctx)


if __name__ == "__main__":
    broadcaster_agent.run()
