"""The hands-free loop: listen -> verify speaker -> transcribe -> wake word -> act -> speak."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from openvision.voice.features import FloatArray
from openvision.voice.stt import SpeechToText
from openvision.voice.tts import TextToSpeech
from openvision.voice.verifier import SpeakerVerifier
from openvision.voice.wakeword import strip_wake_word

log = logging.getLogger(__name__)


@dataclass
class VoiceTurn:
    heard: str
    command: str | None
    speaker: str | None
    accepted: bool
    reason: str = ""
    reply: str | None = None


class VoicePipeline:
    def __init__(
        self,
        stt: SpeechToText,
        tts: TextToSpeech,
        handler: Callable[[str], str],
        verifier: SpeakerVerifier | None = None,
        wake_words: list[str] | None = None,
        require_wake_word: bool = True,
        sample_rate: int = 16000,
        conversation_window: int = 1,
    ) -> None:
        self.stt = stt
        self.tts = tts
        self.handler = handler
        self.verifier = verifier
        self.wake_words = wake_words or ["vision"]
        self.require_wake_word = require_wake_word
        self.sample_rate = sample_rate
        # After a reply, the next N utterances don't need the wake word (natural follow-ups).
        self.conversation_window = conversation_window
        self._follow_ups = 0

    def process(self, audio: FloatArray) -> VoiceTurn:
        speaker = None
        if self.verifier is not None:
            # Verify *before* transcribing: strangers' speech is never transcribed or sent.
            result = self.verifier.verify_owner(audio)
            if not result.accepted:
                return VoiceTurn("", None, result.speaker, False, result.reason)
            speaker = result.speaker
        heard = self.stt.transcribe(audio, self.sample_rate).text
        if not heard:
            return VoiceTurn("", None, speaker, True, "silence")
        command: str | None = heard
        if self.require_wake_word:
            if self._follow_ups > 0:
                self._follow_ups -= 1  # a follow-up inside the conversation window
            else:
                command = strip_wake_word(heard, self.wake_words)
                if command is None:
                    return VoiceTurn(heard, None, speaker, True, "no wake word")
                self._follow_ups = self.conversation_window
        if not command:
            self.tts.say("¿Sí?")
            return VoiceTurn(heard, "", speaker, True, "wake word only")
        reply = self.handler(command)
        self.tts.say(reply)
        return VoiceTurn(heard, command, speaker, True, reply=reply)

    def run(self, utterances: Iterator[FloatArray],
            on_turn: Callable[[VoiceTurn], None] | None = None) -> None:
        for audio in utterances:
            try:
                turn = self.process(audio)
            except Exception:  # keep listening even if one turn fails
                log.exception("Voice turn failed")
                continue
            if on_turn:
                on_turn(turn)
