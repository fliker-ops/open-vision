"""Voice profiles: enrollment, calibrated thresholds, adaptive updates and storage.

A profile keeps every enrollment embedding (not only the average) so that

* the decision threshold is calibrated *per person* from leave-one-out scores,
* the dependency-free encoder can weight each feature by how stable it is for this voice,
* the profile keeps improving with high-confidence verified utterances.

``score`` always returns a similarity in (0, 1], higher = more alike, whatever the metric.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from openvision.voice.encoders import l2norm
from openvision.voice.features import FloatArray

MAX_SAMPLES = 60  # rolling window for adaptive enrollment
DEFAULT_THRESHOLDS = {"cosine": 0.60, "zdist": 1 / (1 + 2.5)}


def cosine(a: FloatArray, b: FloatArray) -> float:
    return float(np.dot(l2norm(a), l2norm(b)))


def _zdist(x: FloatArray, embs: np.ndarray) -> float:
    mu = embs.mean(axis=0)
    sd = embs.std(axis=0)
    sd = np.maximum(sd, np.median(sd) + 1e-6)  # floor tiny variances (few samples)
    return float(np.sqrt(np.mean(((x - mu) / sd) ** 2)))


@dataclass
class VoiceProfile:
    name: str
    encoder: str
    embeddings: list[FloatArray] = field(default_factory=list)
    is_owner: bool = False
    created: float = field(default_factory=time.time)
    threshold_override: float | None = None
    metric: str = "cosine"

    # -- scoring --------------------------------------------------------------------
    def _similarity(self, emb: FloatArray, pool: list[FloatArray]) -> float:
        if self.metric == "zdist":
            if len(pool) < 2:
                return 0.0
            return 1.0 / (1.0 + _zdist(np.asarray(emb), np.stack(pool)))
        return cosine(emb, np.mean(np.stack(pool), axis=0))

    def score(self, emb: FloatArray) -> float:
        if not self.embeddings:
            raise ValueError(f"Profile '{self.name}' has no enrollment samples")
        return self._similarity(emb, self.embeddings)

    def loo_scores(self) -> list[float]:
        """Leave-one-out similarity of each sample to the rest of the profile."""
        e = self.embeddings
        if len(e) < 3:
            return []
        return [self._similarity(e[i], e[:i] + e[i + 1:]) for i in range(len(e))]

    @property
    def threshold(self) -> float:
        """Calibrated as ``mean - 3*std`` of the leave-one-out scores (covers ~99.7% of genuine
        attempts if scores are roughly normal), bounded to a sane range per metric."""
        if self.threshold_override is not None:
            return self.threshold_override
        scores = self.loo_scores()
        if len(scores) < 3:
            return DEFAULT_THRESHOLDS.get(self.metric, 0.6)
        mu, sd = float(np.mean(scores)), float(np.std(scores))
        lo, hi = (0.28, 0.40) if self.metric == "zdist" else (0.30, 0.95)
        return float(np.clip(mu - 3 * max(sd, 0.01), lo, hi))

    # -- enrollment -----------------------------------------------------------------
    def enroll(self, emb: FloatArray) -> None:
        emb = np.asarray(emb, dtype=np.float32)
        self.embeddings.append(l2norm(emb) if self.metric == "cosine" else emb)
        if len(self.embeddings) > MAX_SAMPLES:
            # keep the original enrollment (first 10) + the most recent adaptive samples
            self.embeddings = self.embeddings[:10] + self.embeddings[-(MAX_SAMPLES - 10):]

    def quality(self) -> dict[str, float]:
        scores = self.loo_scores()
        return {
            "samples": float(len(self.embeddings)),
            "consistency": float(np.mean(scores)) if scores else 0.0,
            "threshold": self.threshold,
        }

    # -- storage (embeddings only; raw audio is never written to disk) ----------------
    def save(self, directory: Path) -> Path:
        directory.mkdir(parents=True, exist_ok=True)
        base = directory / _safe(self.name)
        np.save(base.with_suffix(".npy"), np.stack(self.embeddings))
        base.with_suffix(".json").write_text(json.dumps({
            "name": self.name, "encoder": self.encoder, "metric": self.metric,
            "is_owner": self.is_owner, "created": self.created,
            "threshold_override": self.threshold_override,
        }, indent=2), encoding="utf-8")
        return base.with_suffix(".json")

    @classmethod
    def load(cls, meta_path: Path) -> VoiceProfile:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        embs = np.load(meta_path.with_suffix(".npy"))
        return cls(meta["name"], meta["encoder"], [e.astype(np.float32) for e in embs],
                   meta.get("is_owner", False), meta.get("created", 0.0),
                   meta.get("threshold_override"), meta.get("metric", "cosine"))


def _safe(name: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in name.lower()) or "user"


class ProfileStore:
    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def all(self) -> list[VoiceProfile]:
        if not self.directory.exists():
            return []
        return [VoiceProfile.load(p) for p in sorted(self.directory.glob("*.json"))]

    def get(self, name: str) -> VoiceProfile | None:
        path = self.directory / (_safe(name) + ".json")
        return VoiceProfile.load(path) if path.exists() else None

    def owner(self) -> VoiceProfile | None:
        return next((p for p in self.all() if p.is_owner), None)

    def save(self, profile: VoiceProfile) -> None:
        if profile.is_owner:
            for other in self.all():
                if other.is_owner and other.name != profile.name:
                    other.is_owner = False
                    other.save(self.directory)
        profile.save(self.directory)

    def delete(self, name: str) -> bool:
        base = self.directory / _safe(name)
        found = False
        for suffix in (".json", ".npy"):
            p = base.with_suffix(suffix)
            if p.exists():
                p.unlink()
                found = True
        return found
