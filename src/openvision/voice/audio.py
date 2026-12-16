"""Microphone capture and energy-based voice activity segmentation."""

from __future__ import annotations

import collections
import queue
from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np

from openvision.voice.features import FloatArray


@dataclass
class VADConfig:
    sample_rate: int = 16000
    block_ms: int = 30
    start_db: float = 12.0  # dB above the noise floor to start an utterance
    stop_silence_ms: int = 700
    pre_roll_ms: int = 300
    max_seconds: float = 20.0


class EnergyVAD:
    """Adaptive-noise-floor VAD that turns a stream of blocks into utterances."""

    def __init__(self, cfg: VADConfig | None = None) -> None:
        self.cfg = cfg or VADConfig()
        self.noise_db = -60.0

    @staticmethod
    def block_db(block: FloatArray) -> float:
        return float(10 * np.log10(np.mean(np.square(block)) + 1e-12))

    def segment(self, blocks: Iterator[FloatArray]) -> Iterator[FloatArray]:
        c = self.cfg
        pre = collections.deque(maxlen=max(1, c.pre_roll_ms // c.block_ms))
        voiced: list[FloatArray] = []
        silence = 0
        max_blocks = int(c.max_seconds * 1000 / c.block_ms)
        for block in blocks:
            db = self.block_db(block)
            if not voiced:
                if db > self.noise_db + c.start_db:
                    voiced = [*pre, block]
                    silence = 0
                else:
                    self.noise_db = 0.95 * self.noise_db + 0.05 * db  # track the room
                    pre.append(block)
                continue
            voiced.append(block)
            silence = silence + c.block_ms if db < self.noise_db + c.start_db / 2 else 0
            if silence >= c.stop_silence_ms or len(voiced) >= max_blocks:
                trailing = silence // c.block_ms  # drop the closing silence
                kept = voiced[: len(voiced) - trailing] if trailing else voiced
                yield np.concatenate(kept).astype(np.float32)
                voiced, silence = [], 0
                pre.clear()


class Microphone:  # pragma: no cover - needs hardware
    def __init__(self, sample_rate: int = 16000, block_ms: int = 30,
                 device: int | str | None = None) -> None:
        import sounddevice as sd

        self.sd = sd
        self.sample_rate = sample_rate
        self.blocksize = int(sample_rate * block_ms / 1000)
        self.device = device
        self._q: queue.Queue[FloatArray] = queue.Queue()

    def blocks(self) -> Iterator[FloatArray]:
        def callback(indata, frames, time, status):  # type: ignore[no-untyped-def]
            self._q.put(indata[:, 0].copy())

        with self.sd.InputStream(samplerate=self.sample_rate, channels=1, dtype="float32",
                                 blocksize=self.blocksize, device=self.device,
                                 callback=callback):
            while True:
                yield self._q.get()

    def record(self, seconds: float) -> FloatArray:
        audio = self.sd.rec(int(seconds * self.sample_rate), samplerate=self.sample_rate,
                            channels=1, dtype="float32", device=self.device)
        self.sd.wait()
        return audio[:, 0]
