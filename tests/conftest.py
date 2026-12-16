from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest

from openvision.config import AppConfig, LLMConfig
from openvision.context import ToolContext
from openvision.deps import DependencyManager
from openvision.llm.base import LLMProvider, LLMResponse, Message, ToolSpec
from openvision.memory.store import MemoryStore
from openvision.safety.permissions import AutoApprove, PermissionManager, Risk


class ScriptedLLM(LLMProvider):
    """Returns pre-baked responses in order and records what it was sent."""

    def __init__(self, responses: list[LLMResponse | Callable[[list[Message]], LLMResponse]],
                 vision: bool = False, local: bool = True, name: str = "scripted") -> None:
        self.responses = list(responses)
        self.calls: list[tuple[list[Message], str, list[ToolSpec] | None]] = []
        self.supports_vision = vision
        self.is_local = local
        self.name = name

    def chat(self, messages, *, system="", tools=None):  # type: ignore[no-untyped-def]
        self.calls.append((list(messages), system, tools))
        nxt = self.responses.pop(0)
        return nxt(messages) if callable(nxt) else nxt


class RecordingConfirmer:
    def __init__(self, answer: bool = True) -> None:
        self.answer = answer
        self.asked: list[tuple[str, str, Risk]] = []

    def confirm(self, title: str, detail: str, risk: Risk) -> bool:
        self.asked.append((title, detail, risk))
        return self.answer


@pytest.fixture
def cfg(tmp_path: Path) -> AppConfig:
    return AppConfig(workspace=tmp_path / "ws", data_dir=tmp_path / "data",
                     llm=LLMConfig(providers=[], vision_providers=[]))


@pytest.fixture
def ctx(cfg: AppConfig) -> ToolContext:
    perms = PermissionManager(AutoApprove())
    return ToolContext(config=cfg, permissions=perms, deps=DependencyManager(perms),
                       memory=MemoryStore())


VOWELS = [(730, 1090, 2440), (270, 2290, 3010), (300, 870, 2240), (530, 1840, 2480),
          (640, 1190, 2390)]


def synth_voice(f0: float, tract: float, seed: int, seconds: float = 2.0,
                sr: int = 16000) -> np.ndarray:
    """A crude source-filter 'voice': glottal pulses through formant resonators.

    ``f0`` (pitch) and ``tract`` (vocal-tract length scale) define the speaker; ``seed`` picks
    which vowels are said, so every utterance has different content.
    """
    rng = np.random.default_rng(seed)
    seg = int(0.2 * sr)
    out = []
    for _ in range(int(seconds / 0.2)):
        formants = VOWELS[rng.integers(len(VOWELS))]
        pitch = f0 * (1 + 0.05 * rng.standard_normal())
        phase = np.cumsum(np.full(seg, pitch) / sr)
        y = (np.mod(phase, 1) < 0.02).astype(float) + 0.02 * rng.standard_normal(seg)
        for f in formants:
            y = _iir_resonator(y, f * tract, 80 + f * 0.05, sr)
        out.append(y * np.hanning(seg))
    audio = np.concatenate(out)
    return (audio / np.abs(audio).max() * 0.5).astype(np.float32)


def _iir_resonator(x: np.ndarray, f: float, bw: float, sr: int) -> np.ndarray:
    r = np.exp(-np.pi * bw / sr)
    a1, a2 = -2 * r * np.cos(2 * np.pi * f / sr), r * r
    y = np.zeros_like(x)
    y1 = y2 = 0.0
    for n in range(len(x)):
        y0 = x[n] - a1 * y1 - a2 * y2
        y[n] = y0
        y2, y1 = y1, y0
    return y
