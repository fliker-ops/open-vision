"""Text-to-speech backends."""

from __future__ import annotations

import re
from typing import Protocol


class TextToSpeech(Protocol):
    def say(self, text: str) -> None: ...


def speakable(text: str, limit: int = 600) -> str:
    """Remove markdown and code so the voice reads only prose."""
    text = re.sub(r"```.*?```", " (code shown on screen) ", text, flags=re.S)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"[*_#>\[\]]", "", text)
    text = re.sub(r"\(https?://\S+\)", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


class Pyttsx3TTS:  # pragma: no cover - needs an audio device
    def __init__(self, rate: int = 185, language: str = "es") -> None:
        import pyttsx3

        self.engine = pyttsx3.init()
        self.engine.setProperty("rate", rate)
        for voice in self.engine.getProperty("voices"):
            langs = " ".join(str(x) for x in (getattr(voice, "languages", []) or []))
            if language in (voice.id + voice.name + langs).lower():
                self.engine.setProperty("voice", voice.id)
                break

    def say(self, text: str) -> None:
        self.engine.say(speakable(text))
        self.engine.runAndWait()


class PrintTTS:
    """Fallback that just prints (used when no audio output is available)."""

    def say(self, text: str) -> None:
        print(f"🔊 {speakable(text)}")
