"""Voice stack: capture, VAD, speaker verification, speech-to-text, text-to-speech."""

from openvision.voice.profile import VoiceProfile
from openvision.voice.verifier import SpeakerVerifier, VerificationResult

__all__ = ["SpeakerVerifier", "VerificationResult", "VoiceProfile"]
