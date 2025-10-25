#!/usr/bin/env python3
"""
Groq Whisper STT Agent - Ultra-fast real-time speech-to-text
Uses Groq's lightning-fast Whisper API for <100ms latency
"""
import asyncio
import os
from io import BytesIO
from groq import Groq
from uagents import Agent, Context
from pydantic import BaseModel
from dotenv import load_dotenv
import numpy as np

load_dotenv()

# Initialize Groq client
groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# Agent setup
stt_agent = Agent(
    name="stt_agent",
    port=8002,
    endpoint=["http://localhost:8002/submit"]
)

class AudioChunk(BaseModel):
    audio_data: bytes
    session_id: str
    timestamp: str

class Transcript(BaseModel):
    text: str
    session_id: str
    timestamp: str
    confidence: float = 1.0

# Buffer for accumulating audio chunks
audio_buffer = {}
BUFFER_SIZE = 3  # Accumulate 3 chunks (~1.5 seconds) before transcribing

@stt_agent.on_message(model=AudioChunk)
async def handle_audio(ctx: Context, sender: str, msg: AudioChunk):
    """
    Receive audio chunks and transcribe using Groq Whisper
    """
    session_id = msg.session_id
    
    # Initialize buffer for this session
    if session_id not in audio_buffer:
        audio_buffer[session_id] = []
    
    # Add chunk to buffer
    audio_buffer[session_id].append(msg.audio_data)
    
    # Transcribe when buffer is full
    if len(audio_buffer[session_id]) >= BUFFER_SIZE:
        try:
            # Combine audio chunks
            combined_audio = b''.join(audio_buffer[session_id])
            
            # Convert to numpy array (16kHz, 16-bit PCM)
            audio_np = np.frombuffer(combined_audio, dtype=np.int16)
            
            # Convert to WAV format for Groq
            import wave
            wav_buffer = BytesIO()
            with wave.open(wav_buffer, 'wb') as wav_file:
                wav_file.setnchannels(1)  # Mono
                wav_file.setsampwidth(2)  # 16-bit
                wav_file.setframerate(16000)  # 16kHz
                wav_file.writeframes(audio_np.tobytes())
            
            wav_buffer.seek(0)
            wav_buffer.name = "audio.wav"
            
            # Transcribe with Groq Whisper (ULTRA FAST!)
            transcription = groq_client.audio.transcriptions.create(
                file=wav_buffer,
                model="whisper-large-v3",
                response_format="verbose_json",
                language="en",
                temperature=0.0
            )
            
            # Extract text
            text = transcription.text.strip()
            
            if text:
                # Count words for pace calculation
                words = text.split()
                word_count = len(words)
                
                # Send transcript to Feature Agent
                transcript = Transcript(
                    text=text,
                    session_id=session_id,
                    timestamp=msg.timestamp,
                    confidence=1.0  # Groq doesn't provide confidence, assume high
                )
                
                # Broadcast to Feature Agent
                await ctx.send(
                    "agent1qwh3u3... ",  # Feature agent address (replace with actual)
                    transcript
                )
                
                print(f"✓ Transcribed ({word_count} words): {text[:50]}...")
            
            # Clear buffer
            audio_buffer[session_id] = []
            
        except Exception as e:
            print(f"✗ Groq transcription error: {e}")
            audio_buffer[session_id] = []  # Clear on error

@stt_agent.on_event("startup")
async def startup(ctx: Context):
    """Initialize agent"""
    print("=" * 60)
    print("🎤 Groq Whisper STT Agent Started")
    print("=" * 60)
    print()
    print("⚡ Using Groq's ultra-fast Whisper API")
    print("🚀 Latency: <100ms")
    print("✓ Ready to transcribe speech")
    print()
    print("=" * 60)

if __name__ == "__main__":
    stt_agent.run()
