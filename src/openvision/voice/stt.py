"""Speech-to-text backends."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np

from openvision.voice.features import FloatArray


@dataclass
class Transcript:
    text: str
    language: str | None = None


class SpeechToText(Protocol):
    def transcribe(self, audio: FloatArray, sr: int = 16000) -> Transcript: ...


class WhisperSTT:  # pragma: no cover - needs model download
    """Local, offline transcription with faster-whisper (CTranslate2)."""

    def __init__(self, model: str = "small", language: str | None = None) -> None:
        from faster_whisper import WhisperModel

        self.model = WhisperModel(model, device="auto", compute_type="int8")
        self.language = language

    def transcribe(self, audio: FloatArray, sr: int = 16000) -> Transcript:
        if sr != 16000:
            raise ValueError("Whisper expects 16 kHz audio")
        segments, info = self.model.transcribe(np.asarray(audio, dtype=np.float32),
                                               language=self.language, vad_filter=True)
        return Transcript(" ".join(s.text.strip() for s in segments).strip(), info.language)
