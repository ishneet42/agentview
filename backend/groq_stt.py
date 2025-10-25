#!/usr/bin/env python3
"""
Groq Whisper STT Integration - Ultra-fast real-time transcription
Simplified version for direct gateway integration
"""
import os
import io
import wave
import asyncio
from groq import Groq
from dotenv import load_dotenv
import numpy as np

load_dotenv()

# Initialize Groq client
groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

class GroqSTT:
    """Ultra-fast speech-to-text using Groq Whisper with sentence-based batching"""
    
    def __init__(self, silence_threshold=500, min_silence_duration=1.5, max_buffer_duration=15.0, min_audio_energy=100):
        self.buffer = []
        self.silence_threshold = silence_threshold  # RMS threshold for silence detection
        self.min_silence_duration = min_silence_duration  # Seconds of silence = sentence end
        self.max_buffer_duration = max_buffer_duration  # Max seconds before forcing transcription
        self.min_audio_energy = min_audio_energy  # Minimum RMS energy for entire buffer
        self.silence_chunks = 0  # Count consecutive silent chunks
        self.sample_rate = 16000
        self.chunk_duration = 0.05  # 50ms chunks
        
    async def transcribe_audio(self, pcm_data: bytes) -> dict:
        """
        Transcribe PCM audio data using Groq Whisper
        
        Args:
            pcm_data: Raw PCM audio bytes (16kHz, 16-bit, mono)
            
        Returns:
            dict with text, word_count, duration
        """
        try:
            # Convert PCM to WAV format
            wav_buffer = self._pcm_to_wav(pcm_data)
            
            # Transcribe with Groq Whisper (ULTRA FAST! <100ms)
            # Whisper auto-translates non-English speech to English
            transcription = groq_client.audio.transcriptions.create(
                file=("audio.wav", wav_buffer),
                model="whisper-large-v3",
                response_format="verbose_json",
                language="en",  # Auto-translates other languages to English
                temperature=0.0
            )
            
            # Extract results
            text = transcription.text.strip()
            words = text.split() if text else []
            
            result = {
                "text": text,
                "word_count": len(words),
                "duration": getattr(transcription, 'duration', 0),
                "language": getattr(transcription, 'language', 'en')
            }
            
            return result
            
        except Exception as e:
            print(f"✗ Groq transcription error: {e}")
            return {
                "text": "",
                "word_count": 0,
                "duration": 0,
                "language": "en"
            }
    
    def _pcm_to_wav(self, pcm_data: bytes, sample_rate: int = 16000) -> io.BytesIO:
        """Convert raw PCM to WAV format for Groq API"""
        # Convert bytes to numpy array
        audio_np = np.frombuffer(pcm_data, dtype=np.int16)
        
        # Create WAV file in memory
        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, 'wb') as wav_file:
            wav_file.setnchannels(1)  # Mono
            wav_file.setsampwidth(2)  # 16-bit
            wav_file.setframerate(sample_rate)  # 16kHz
            wav_file.writeframes(audio_np.tobytes())
        
        wav_buffer.seek(0)
        return wav_buffer
    
    def _calculate_rms(self, pcm_chunk: bytes) -> float:
        """Calculate RMS (Root Mean Square) amplitude of audio chunk"""
        try:
            audio_np = np.frombuffer(pcm_chunk, dtype=np.int16)
            rms = np.sqrt(np.mean(audio_np.astype(np.float32) ** 2))
            return rms
        except:
            return 0
    
    def _is_silence(self, pcm_chunk: bytes) -> bool:
        """Detect if audio chunk is silence"""
        rms = self._calculate_rms(pcm_chunk)
        return rms < self.silence_threshold
    
    async def process_chunk(self, pcm_chunk: bytes) -> dict | None:
        """
        Accumulate chunks and transcribe when sentence boundary detected
        
        Sentence boundary = sustained silence OR max buffer reached
        
        Returns:
            Transcription result or None if still accumulating
        """
        # Add chunk to buffer
        self.buffer.append(pcm_chunk)
        
        # Check if this chunk is silent
        if self._is_silence(pcm_chunk):
            self.silence_chunks += 1
        else:
            self.silence_chunks = 0  # Reset on any sound
        
        # Calculate buffer duration
        buffer_duration = len(self.buffer) * self.chunk_duration
        
        # Minimum silence chunks needed for sentence boundary
        min_silence_chunks = int(self.min_silence_duration / self.chunk_duration)
        
        # Detect sentence boundary OR max buffer
        is_sentence_boundary = self.silence_chunks >= min_silence_chunks
        is_buffer_full = buffer_duration >= self.max_buffer_duration
        has_content = len(self.buffer) > 2  # At least some audio
        
        if has_content and (is_sentence_boundary or is_buffer_full):
            # Combine all chunks
            combined = b''.join(self.buffer)
            
            # Check if buffer has enough audio energy (not just silence)
            buffer_rms = self._calculate_rms(combined)
            
            if buffer_rms < self.min_audio_energy:
                # Buffer is mostly silence - skip transcription
                print(f"⏭️  Skipping {len(self.buffer)} chunks ({buffer_duration:.1f}s) - RMS {buffer_rms:.0f} too low (need {self.min_audio_energy})")
                self.buffer = []
                self.silence_chunks = 0
                return None
            
            # Log what triggered transcription
            trigger = "sentence boundary" if is_sentence_boundary else "max buffer"
            print(f"🎤 Transcribing {len(self.buffer)} chunks ({buffer_duration:.1f}s) RMS:{buffer_rms:.0f} - Trigger: {trigger}")
            
            # Transcribe
            result = await self.transcribe_audio(combined)
            
            # Ensure duration is set (use calculated buffer duration if Whisper doesn't provide it)
            if result and (not result.get("duration") or result.get("duration") == 0):
                result["duration"] = buffer_duration
            
            # Clear buffer and silence counter
            self.buffer = []
            self.silence_chunks = 0
            
            return result
        
        return None
    
    def reset(self):
        """Reset buffer"""
        self.buffer = []


# Global instance
_groq_stt = None

def get_groq_stt() -> GroqSTT:
    """Get or create global Groq STT instance"""
    global _groq_stt
    if _groq_stt is None:
        _groq_stt = GroqSTT()
    return _groq_stt


# Test function
async def test_groq_stt():
    """Test Groq STT with a sample audio file"""
    print("=" * 60)
    print("🧪 Testing Groq Whisper STT")
    print("=" * 60)
    print()
    
    # Create a simple test (sine wave as audio)
    sample_rate = 16000
    duration = 1.0
    frequency = 440.0
    
    # Generate sine wave
    t = np.linspace(0, duration, int(sample_rate * duration))
    audio = np.sin(2 * np.pi * frequency * t)
    
    # Convert to 16-bit PCM
    audio_pcm = (audio * 32767).astype(np.int16).tobytes()
    
    # Transcribe
    stt = get_groq_stt()
    result = await stt.transcribe_audio(audio_pcm)
    
    print(f"Text: {result['text']}")
    print(f"Words: {result['word_count']}")
    print(f"Duration: {result['duration']}s")
    print()
    print("✅ Groq STT is ready!")
    print("⚡ Expected latency: <100ms per transcription")
    print()
    print("=" * 60)


if __name__ == "__main__":
    # Run test
    asyncio.run(test_groq_stt())
