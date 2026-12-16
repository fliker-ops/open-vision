"""Decide whether an utterance was spoken by an enrolled person (and by the owner)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from openvision.voice.encoders import SpeakerEncoder
from openvision.voice.features import FloatArray
from openvision.voice.profile import VoiceProfile

MIN_SECONDS = 0.8


@dataclass
class VerificationResult:
    accepted: bool
    speaker: str | None
    score: float
    threshold: float
    reason: str = ""


class SpeakerVerifier:
    """Open-set verification against one or more profiles.

    An utterance is accepted for profile P when its similarity to P passes P's calibrated
    threshold *and* P scores higher than every other enrolled person (so a household member
    who sounds similar to the owner is attributed to themselves, not to the owner).
    """

    def __init__(self, encoder: SpeakerEncoder, profiles: list[VoiceProfile],
                 sample_rate: int = 16000, adaptive: bool = True,
                 adapt_margin: float = 0.05) -> None:
        self.encoder = encoder
        self.profiles = profiles
        self.sample_rate = sample_rate
        self.adaptive = adaptive
        self.adapt_margin = adapt_margin

    def embed(self, audio: FloatArray) -> FloatArray:
        return self.encoder.embed(np.asarray(audio, dtype=np.float32), self.sample_rate)

    def identify(self, audio: FloatArray) -> VerificationResult:
        usable = [p for p in self.profiles if p.embeddings]
        if not usable:
            return VerificationResult(False, None, 0.0, 1.0, "no enrolled voices")
        if len(audio) < MIN_SECONDS * self.sample_rate:
            return VerificationResult(False, None, 0.0, 1.0, "utterance too short")
        emb = self.embed(audio)
        scored = sorted(((p.score(emb), p) for p in usable), key=lambda s: -s[0])
        best_score, best = scored[0]
        if best_score < best.threshold:
            return VerificationResult(False, None, best_score, best.threshold,
                                      "voice not recognised")
        if self.adaptive and best_score >= best.threshold + self.adapt_margin:
            best.enroll(emb)
        return VerificationResult(True, best.name, best_score, best.threshold)

    def verify_owner(self, audio: FloatArray) -> VerificationResult:
        result = self.identify(audio)
        owner = next((p for p in self.profiles if p.is_owner), None)
        if owner is None:
            return VerificationResult(False, None, 0.0, 1.0, "no owner enrolled")
        if result.accepted and result.speaker != owner.name:
            return VerificationResult(False, result.speaker, result.score, result.threshold,
                                      f"speaker is {result.speaker}, not the owner")
        return result
