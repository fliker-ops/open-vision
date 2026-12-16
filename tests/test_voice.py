"""Speaker verification on synthetic voices (different pitch + vocal-tract length)."""

import numpy as np
import pytest

from openvision.voice.audio import EnergyVAD, VADConfig
from openvision.voice.encoders import MFCCStatsEncoder
from openvision.voice.features import log_mel, mfcc
from openvision.voice.pipeline import VoicePipeline
from openvision.voice.profile import ProfileStore, VoiceProfile
from openvision.voice.stt import Transcript
from openvision.voice.verifier import SpeakerVerifier
from openvision.voice.wakeword import strip_wake_word
from tests.conftest import synth_voice

OWNER = (120.0, 1.00)
STRANGERS = [(210.0, 1.18), (100.0, 0.92), (160.0, 1.08)]


@pytest.fixture(scope="module")
def encoder() -> MFCCStatsEncoder:
    return MFCCStatsEncoder()


@pytest.fixture(scope="module")
def owner(encoder) -> VoiceProfile:
    p = VoiceProfile("onofre", encoder.name, is_owner=True, metric=encoder.metric)
    for seed in range(6):
        p.enroll(encoder.embed(synth_voice(*OWNER, seed=seed)))
    return p


def test_features_shapes() -> None:
    audio = synth_voice(*OWNER, seed=1, seconds=1.0)
    assert log_mel(audio).shape[1] == 40
    assert mfcc(audio).shape[1] == 20


def test_owner_accepted_strangers_rejected(encoder, owner) -> None:
    verifier = SpeakerVerifier(encoder, [owner], adaptive=False)
    for seed in range(100, 104):
        r = verifier.verify_owner(synth_voice(*OWNER, seed=seed))
        assert r.accepted, r
    for voice in STRANGERS:
        for seed in range(200, 203):
            r = verifier.verify_owner(synth_voice(*voice, seed=seed))
            assert not r.accepted, (voice, r)


def test_household_member_is_not_the_owner(encoder, owner) -> None:
    sister = VoiceProfile("hermana", encoder.name, metric=encoder.metric)
    for seed in range(10, 16):
        sister.enroll(encoder.embed(synth_voice(*STRANGERS[0], seed=seed)))
    verifier = SpeakerVerifier(encoder, [owner, sister], adaptive=False)
    r = verifier.identify(synth_voice(*STRANGERS[0], seed=300))
    assert r.accepted and r.speaker == "hermana"
    assert not verifier.verify_owner(synth_voice(*STRANGERS[0], seed=301)).accepted


def test_short_audio_rejected(encoder, owner) -> None:
    r = SpeakerVerifier(encoder, [owner]).identify(np.zeros(1000, dtype=np.float32))
    assert not r.accepted and "short" in r.reason


def test_adaptive_enrollment_grows_profile(encoder) -> None:
    p = VoiceProfile("o", encoder.name, is_owner=True, metric=encoder.metric)
    for seed in range(6):
        p.enroll(encoder.embed(synth_voice(*OWNER, seed=seed)))
    v = SpeakerVerifier(encoder, [p], adaptive=True, adapt_margin=0.0)
    before = len(p.embeddings)
    v.identify(synth_voice(*OWNER, seed=500))
    assert len(p.embeddings) == before + 1


def test_profile_store_roundtrip(tmp_path, owner) -> None:
    store = ProfileStore(tmp_path)
    store.save(owner)
    other = VoiceProfile("guest", owner.encoder, [owner.embeddings[0]], is_owner=True,
                         metric=owner.metric)
    store.save(other)  # new owner demotes the previous one
    loaded = {p.name: p for p in store.all()}
    assert loaded["guest"].is_owner and not loaded["onofre"].is_owner
    assert loaded["onofre"].threshold == pytest.approx(owner.threshold)
    assert store.delete("guest") and store.get("guest") is None


def test_energy_vad_segments_utterances() -> None:
    sr = 16000
    block = int(sr * 0.03)
    silence = np.zeros(sr, dtype=np.float32) + 1e-4
    speech = synth_voice(*OWNER, seed=3, seconds=1.0)
    stream = np.concatenate([silence, speech, silence, speech, silence])
    blocks = (stream[i:i + block] for i in range(0, len(stream) - block, block))
    segments = list(EnergyVAD(VADConfig()).segment(blocks))
    assert len(segments) == 2
    assert all(0.8 * sr < len(s) < 1.8 * sr for s in segments)


@pytest.mark.parametrize(("text", "expected"), [
    ("Visión, ábreme Spotify", "ábreme Spotify"),
    ("bision crea un juego", "crea un juego"),
    ("oye visión qué hora es", "qué hora es"),
    ("hey vision", ""),
    ("ayer vi una película", None),
])
def test_wake_word(text, expected) -> None:
    assert strip_wake_word(text, ["vision", "hey vision", "oye visión"]) == expected


class _STT:
    def __init__(self, text: str) -> None:
        self.text = text

    def transcribe(self, audio, sr=16000):  # type: ignore[no-untyped-def]
        return Transcript(self.text)


class _TTS:
    def __init__(self) -> None:
        self.said: list[str] = []

    def say(self, text: str) -> None:
        self.said.append(text)


def test_pipeline_ignores_strangers_before_transcribing(encoder, owner) -> None:
    stt = _STT("visión borra todo")
    stt.transcribe = lambda *a, **k: pytest.fail("stranger audio must not be transcribed")
    handled: list[str] = []
    pipe = VoicePipeline(stt, _TTS(), lambda c: handled.append(c) or "ok",
                         SpeakerVerifier(encoder, [owner], adaptive=False))
    turn = pipe.process(synth_voice(*STRANGERS[1], seed=42))
    assert not turn.accepted and handled == []


def test_pipeline_owner_command_and_follow_up(encoder, owner) -> None:
    tts = _TTS()
    stt = _STT("Visión, qué hora es")
    handled: list[str] = []
    pipe = VoicePipeline(stt, tts, lambda c: handled.append(c) or "Son las 10",
                         SpeakerVerifier(encoder, [owner], adaptive=False))
    turn = pipe.process(synth_voice(*OWNER, seed=77))
    assert turn.accepted and turn.command == "qué hora es" and tts.said == ["Son las 10"]
    stt.text = "y mañana?"  # follow-up without wake word
    assert pipe.process(synth_voice(*OWNER, seed=78)).command == "y mañana?"
    stt.text = "otra cosa"  # window closed: wake word needed again
    assert pipe.process(synth_voice(*OWNER, seed=79)).command is None
