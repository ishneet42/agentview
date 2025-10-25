"""
Ingress Agent - Receives audio frames from gateway and publishes to topic
"""
import asyncio
import aiohttp
from uagents import Agent, Context, Model


class AudioFrame(Model):
    """Audio frame message"""
    timestamp: str
    audio_data: bytes
    sample_rate: int


# Create Ingress Agent
ingress_agent = Agent(
    name="ingress_agent",
    seed="recurte_ingress_seed_2024",
    port=8001,
    endpoint=["http://localhost:8001/submit"]
)

GATEWAY_URL = "http://localhost:8000"


@ingress_agent.on_interval(period=0.05)  # Poll every 50ms
async def poll_audio_frames(ctx: Context):
    """
    Poll gateway for new audio frames and publish to audio topic
    """
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{GATEWAY_URL}/internal/audio_queue") as resp:
                if resp.status == 200:
                    frame_data = await resp.json()

                    if frame_data:
                        # Convert to bytes if needed
                        audio_bytes = frame_data.get("audio_data")
                        if isinstance(audio_bytes, list):
                            audio_bytes = bytes(audio_bytes)

                        # Publish to audio topic for STT Agent
                        await ctx.send(
                            ctx.agent.address,  # Self-send for topic broadcast
                            AudioFrame(
                                timestamp=frame_data["timestamp"],
                                audio_data=audio_bytes,
                                sample_rate=frame_data.get("sample_rate", 16000)
                            )
                        )

    except Exception as e:
        ctx.logger.error(f"Error polling audio: {e}")


@ingress_agent.on_message(model=AudioFrame)
async def handle_audio_frame(ctx: Context, sender: str, msg: AudioFrame):
    """
    Broadcast audio frame to other agents (STT Agent will subscribe)
    """
    # This will be picked up by STT Agent
    ctx.logger.info(f"Audio frame received: {len(msg.audio_data)} bytes @ {msg.sample_rate}Hz")


if __name__ == "__main__":
    ingress_agent.run()
