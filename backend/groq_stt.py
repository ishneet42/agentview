"""
Groq Whisper STT — sentence-level speech-to-text with silence detection.

Accumulates PCM chunks, detects sentence boundaries via sustained silence,
then transcribes the batch with Groq Whisper in <100 ms.
"""

import io
import os
import wave
from typing import Optional

import numpy as np
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

_api_key = os.getenv("GROQ_API_KEY", "")
_client: Optional[Groq] = Groq(api_key=_api_key) if _api_key else None

# Phrases Whisper hallucinates on silence
_HALLUCINATIONS = {
    "thank you", "thanks for watching", "you", "bye", "thanks",
    "thank you for watching", "subtitles by", "the end", "amara.org",
    "hmm", "...",
}


class GroqSTT:
    """Sentence-batched speech-to-text using Groq Whisper."""

    def __init__(
        self,
        silence_threshold: int = 800,
        min_silence_sec: float = 1.5,
        max_buffer_sec: float = 15.0,
        min_energy: int = 300,
        sample_rate: int = 16000,
        chunk_sec: float = 0.05,
    ):
        self.buffer: list[bytes] = []
        self.silence_threshold = silence_threshold
        self.min_silence_sec = min_silence_sec
        self.max_buffer_sec = max_buffer_sec
        self.min_energy = min_energy
        self.sample_rate = sample_rate
        self.chunk_sec = chunk_sec
        self.silence_chunks = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def process_chunk(self, pcm_chunk: bytes) -> Optional[dict]:
        """
        Feed a ~50 ms PCM chunk. Returns a transcription dict when a
        sentence boundary is detected, otherwise None.
        """
        self.buffer.append(pcm_chunk)

        if self._is_silence(pcm_chunk):
            self.silence_chunks += 1
        else:
            self.silence_chunks = 0

        buf_dur = len(self.buffer) * self.chunk_sec
        needed = int(self.min_silence_sec / self.chunk_sec)

        is_boundary = self.silence_chunks >= needed
        is_full = buf_dur >= self.max_buffer_sec

        if len(self.buffer) <= 2 or not (is_boundary or is_full):
            return None

        combined = b"".join(self.buffer)
        rms = self._rms(combined)

        self.buffer.clear()
        self.silence_chunks = 0

        if rms < self.min_energy:
            return None

        return await self._transcribe(combined)

    def reset(self):
        self.buffer.clear()
        self.silence_chunks = 0

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    async def _transcribe(self, pcm: bytes) -> dict:
        empty = {"text": "", "word_count": 0, "duration": 0, "language": "en"}
        if not _client:
            return empty
        try:
            wav = self._to_wav(pcm)
            result = _client.audio.transcriptions.create(
                file=("audio.wav", wav),
                model="whisper-large-v3",
                response_format="verbose_json",
                language="en",
                temperature=0.0,
            )
            text = result.text.strip()
            words = text.split() if text else []

            if text.lower().rstrip(".!?,") in _HALLUCINATIONS:
                return empty
            if len(words) <= 1 and len(text) < 5:
                return empty

            return {
                "text": text,
                "word_count": len(words),
                "duration": getattr(result, "duration", 0),
                "language": getattr(result, "language", "en"),
            }
        except Exception as e:
            print(f"Groq STT error: {e}")
            return empty

    def _to_wav(self, pcm: bytes) -> io.BytesIO:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(self.sample_rate)
            w.writeframes(pcm)
        buf.seek(0)
        return buf

    @staticmethod
    def _rms(pcm: bytes) -> float:
        try:
            a = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
            return float(np.sqrt(np.mean(a ** 2)))
        except Exception:
            return 0.0

    def _is_silence(self, pcm: bytes) -> bool:
        return self._rms(pcm) < self.silence_threshold


# ---------------------------------------------------------------------------
# Singleton
# ---------------------------------------------------------------------------

_instance: Optional[GroqSTT] = None


def get_groq_stt() -> GroqSTT:
    global _instance
    if _instance is None:
        _instance = GroqSTT()
    return _instance
