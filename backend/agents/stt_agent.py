"""
STT Agent - Deepgram streaming speech-to-text
Emits token streams with timings
"""
import os
import asyncio
from typing import List
from datetime import datetime
try:
    from deepgram import DeepgramClient, LiveTranscriptionEvents, LiveOptions
except ImportError:
    # Fallback for newer Deepgram SDK versions
    from deepgram import DeepgramClient
    from deepgram.clients.live.v1 import LiveOptions
    LiveTranscriptionEvents = None  # Handle differently in newer SDK
from uagents import Agent, Context, Model


class TokenStream(Model):
    """Token stream message with timings"""
    tokens: List[str]
    timestamps: List[float]
    transcript: str
    is_final: bool
    created_at: str


class AudioChunk(Model):
    """Audio chunk for processing"""
    audio_data: bytes
    sample_rate: int


# Create STT Agent
stt_agent = Agent(
    name="stt_agent",
    seed="recurte_stt_seed_2024",
    port=8002,
    endpoint=["http://localhost:8002/submit"]
)

# Deepgram client
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")
if not DEEPGRAM_API_KEY:
    raise ValueError("DEEPGRAM_API_KEY is required")

deepgram = DeepgramClient(DEEPGRAM_API_KEY)

# Global state
audio_buffer = asyncio.Queue()
is_streaming = False
connection = None


async def start_deepgram_stream(ctx: Context):
    """Start Deepgram streaming connection"""
    global connection, is_streaming

    if is_streaming:
        return

    try:
        # Configure Deepgram options
        options = LiveOptions(
            model="nova-2",
            language="en-US",
            smart_format=True,
            interim_results=True,
            utterance_end_ms=1000,
            vad_events=True,
            encoding="linear16",
            sample_rate=16000,
        )

        # Create connection
        connection = deepgram.listen.live.v("1")

        # Event handlers
        def on_message(self, result, **kwargs):
            """Handle transcription results"""
            sentence = result.channel.alternatives[0].transcript

            if len(sentence) == 0:
                return

            is_final = result.is_final

            # Extract tokens and timings
            tokens = []
            timestamps = []

            if result.channel.alternatives[0].words:
                for word in result.channel.alternatives[0].words:
                    tokens.append(word.word)
                    timestamps.append(word.start)

            # Publish token stream
            asyncio.create_task(
                ctx.send(
                    ctx.agent.address,
                    TokenStream(
                        tokens=tokens,
                        timestamps=timestamps,
                        transcript=sentence,
                        is_final=is_final,
                        created_at=datetime.now().isoformat()
                    )
                )
            )

            ctx.logger.info(f"{'[FINAL]' if is_final else '[INTERIM]'} {sentence}")

        def on_error(self, error, **kwargs):
            ctx.logger.error(f"Deepgram error: {error}")

        # Register handlers
        connection.on(LiveTranscriptionEvents.Transcript, on_message)
        connection.on(LiveTranscriptionEvents.Error, on_error)

        # Start connection
        if connection.start(options):
            is_streaming = True
            ctx.logger.info("✓ Deepgram streaming started")

            # Process audio buffer
            asyncio.create_task(process_audio_buffer())

    except Exception as e:
        ctx.logger.error(f"Failed to start Deepgram: {e}")


async def process_audio_buffer():
    """Stream audio from buffer to Deepgram"""
    global connection, is_streaming

    while is_streaming:
        try:
            audio_data = await asyncio.wait_for(audio_buffer.get(), timeout=0.1)
            if connection:
                connection.send(audio_data)
        except asyncio.TimeoutError:
            continue
        except Exception as e:
            print(f"Buffer processing error: {e}")
            break


@stt_agent.on_event("startup")
async def startup(ctx: Context):
    """Initialize Deepgram connection on startup"""
    ctx.logger.info("STT Agent starting...")
    await start_deepgram_stream(ctx)


@stt_agent.on_message(model=AudioChunk)
async def handle_audio_chunk(ctx: Context, sender: str, msg: AudioChunk):
    """
    Receive audio chunks and feed to Deepgram
    """
    global is_streaming

    if not is_streaming:
        await start_deepgram_stream(ctx)

    # Add to buffer for streaming
    await audio_buffer.put(msg.audio_data)


@stt_agent.on_message(model=TokenStream)
async def broadcast_tokens(ctx: Context, sender: str, msg: TokenStream):
    """
    Broadcast token stream to Feature and TriggerWord agents
    """
    # This will be picked up by downstream agents
    pass


if __name__ == "__main__":
    stt_agent.run()
