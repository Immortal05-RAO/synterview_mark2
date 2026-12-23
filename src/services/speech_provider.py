import logging
import asyncio
import os
from abc import ABC, abstractmethod
from typing import Any, Dict
import httpx

from src.config import settings

logger = logging.getLogger("synterview")

# Whisper tends to leave fillers out unless the prompt shows that they are wanted
FILLER_PROMPT = "Umm, uh, er, so, like, you know, I mean, basically, actually."


class SpeechToTextProvider(ABC):
    @abstractmethod
    async def transcribe_audio(self, file_path: str) -> Dict[str, Any]:
        """
        Transcribe an audio file.
        Must return dict with keys:
          - transcript: str
          - duration_seconds: float
          - words: List[Dict] with 'start', 'end', 'word' (empty when there is no word timing)
        """


class OpenAISpeechProvider(SpeechToTextProvider):
    def __init__(self, api_key: str = None):
        self.api_key = api_key or settings.openai_speech_key
        self.endpoint = "https://api.openai.com/v1/audio/transcriptions"

    async def transcribe_audio(self, file_path: str) -> Dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                with open(file_path, "rb") as f:
                    response = await client.post(
                        self.endpoint,
                        headers={"Authorization": f"Bearer {self.api_key}"},
                        files={"file": (os.path.basename(file_path), f, "application/octet-stream")},
                        data={
                            "model": "whisper-1",
                            "response_format": "verbose_json",
                            "timestamp_granularities[]": "word",
                            "language": "en",
                            "prompt": FILLER_PROMPT,
                        },
                    )
                response.raise_for_status()
                result = response.json()

            return {
                "transcript": result.get("text", "").strip(),
                "duration_seconds": round(float(result.get("duration", 0.0)), 2),
                "words": [
                    {"start": float(w["start"]), "end": float(w["end"]), "word": str(w["word"]).strip()}
                    for w in result.get("words", [])
                ],
            }
        except Exception as e:
            logger.error(f"OpenAI Speech-to-Text failed: {e}. Using local Whisper.")
            return await LocalWhisperSpeechProvider().transcribe_audio(file_path)


class LocalWhisperSpeechProvider(SpeechToTextProvider):
    """The pretrained Whisper model, run on this machine with faster-whisper (no GPU or PyTorch needed)."""

    _model = None

    @classmethod
    def get_model(cls):
        if cls._model is None:
            from faster_whisper import WhisperModel
            logger.info(f"Loading Whisper model '{settings.WHISPER_MODEL}'...")
            cls._model = WhisperModel(settings.WHISPER_MODEL, device="cpu", compute_type="int8")
        return cls._model

    async def transcribe_audio(self, file_path: str) -> Dict[str, Any]:
        try:
            # Transcription takes seconds of CPU, so it runs in a thread to keep the server answering
            return await asyncio.to_thread(self._transcribe, file_path)
        except Exception as e:
            logger.error(f"[STT ERROR] Local Whisper transcription failed: {e}")
            return await FallbackSpeechProvider().transcribe_audio(file_path)

    def _transcribe(self, file_path: str) -> Dict[str, Any]:
        import librosa
        from faster_whisper.audio import decode_audio

        model = self.get_model()
        # Preprocessing: decode whatever the browser sent to 16 kHz mono, then level the volume
        audio = librosa.util.normalize(decode_audio(file_path, sampling_rate=16000))
        duration = librosa.get_duration(y=audio, sr=16000)

        segments, _ = model.transcribe(audio, language="en", word_timestamps=True, initial_prompt=FILLER_PROMPT)
        segments = list(segments)
        words = [
            {"start": float(w.start), "end": float(w.end), "word": w.word.strip()}
            for segment in segments
            for w in (segment.words or [])
        ]
        return {
            "transcript": " ".join(s.text.strip() for s in segments).strip(),
            "duration_seconds": round(float(duration), 2),
            "words": words,
        }


class FallbackSpeechProvider(SpeechToTextProvider):
    async def transcribe_audio(self, file_path: str) -> Dict[str, Any]:
        """
        Used when no real STT engine is available.
        Only DEMO_MODE returns a canned transcript; otherwise the transcript is empty so
        the caller can fall back to the typed answer or report that no speech was detected
        instead of scoring made-up text.
        """
        empty = {"transcript": "", "duration_seconds": 0.0, "words": []}
        if not settings.DEMO_MODE:
            logger.warning("No speech-to-text engine available; returning an empty transcript.")
            return empty

        file_size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
        if file_size <= 0:
            return empty

        return {
            "transcript": "Thank you for the question. In my response I explained the core technical architecture and trade-offs.",
            "duration_seconds": max(1.0, round(file_size / 16000.0, 2)),
            "words": [],
        }


def get_speech_provider() -> SpeechToTextProvider:
    provider_type = settings.SPEECH_PROVIDER.lower()
    if settings.DEMO_MODE or provider_type == "fallback":
        return FallbackSpeechProvider()

    if provider_type == "openai" and settings.openai_speech_key:
        return OpenAISpeechProvider(api_key=settings.openai_speech_key)

    try:
        import faster_whisper  # noqa: F401
        return LocalWhisperSpeechProvider()
    except Exception as e:
        logger.warning(f"Local whisper unavailable ({e}). Falling back to FallbackSpeechProvider.")
        return FallbackSpeechProvider()
