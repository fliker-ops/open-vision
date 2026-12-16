"""Speaker encoders: audio -> fixed-size voice embedding.

* ``EcapaEncoder``  - SpeechBrain ECAPA-TDNN (state of the art, needs the ``voice-pro`` extra).
* ``MFCCStatsEncoder`` - dependency-free fallback: statistics pooling over MFCCs + deltas,
  scored with a per-speaker normalised distance (works well with a handful of samples).
"""

from __future__ import annotations

import logging
from typing import Protocol

import numpy as np

from openvision.voice.features import FloatArray, deltas, energy_mask, mfcc

log = logging.getLogger(__name__)


class SpeakerEncoder(Protocol):
    name: str
    dim: int
    metric: str  # "cosine" (embedding space) or "zdist" (per-speaker normalised distance)

    def embed(self, audio: FloatArray, sr: int = 16000) -> FloatArray: ...


def l2norm(v: FloatArray) -> FloatArray:
    n = float(np.linalg.norm(v))
    return (v / n).astype(np.float32) if n > 0 else v.astype(np.float32)


class MFCCStatsEncoder:
    name = "mfcc-stats"
    metric = "zdist"

    def __init__(self, n_mfcc: int = 20) -> None:
        self.n_mfcc = n_mfcc
        self.dim = n_mfcc * 2 * 2

    def embed(self, audio: FloatArray, sr: int = 16000) -> FloatArray:
        audio = np.asarray(audio, dtype=np.float32)
        feats = mfcc(audio, sr, self.n_mfcc)
        mask = energy_mask(audio, sr)[: len(feats)]
        if mask.sum() >= 10:
            feats = feats[mask]
        feats = feats[:, 1:]  # drop c0 (loudness)
        feats = np.concatenate([feats, deltas(feats)], axis=1)
        stats = np.concatenate([feats.mean(axis=0), feats.std(axis=0)])
        return np.pad(stats, (0, max(0, self.dim - len(stats))))[: self.dim].astype(np.float32)


class EcapaEncoder:  # pragma: no cover - requires torch + model download
    name = "ecapa-tdnn"
    dim = 192
    metric = "cosine"

    def __init__(self, savedir: str | None = None) -> None:
        import torch
        from speechbrain.inference.speaker import EncoderClassifier

        self._torch = torch
        self.model = EncoderClassifier.from_hparams(
            source="speechbrain/spkrec-ecapa-voxceleb", savedir=savedir,
            run_opts={"device": "cuda" if torch.cuda.is_available() else "cpu"})

    def embed(self, audio: FloatArray, sr: int = 16000) -> FloatArray:
        if sr != 16000:
            raise ValueError("ECAPA expects 16 kHz audio")
        wav = self._torch.tensor(np.asarray(audio, dtype=np.float32)).unsqueeze(0)
        with self._torch.no_grad():
            emb = self.model.encode_batch(wav).squeeze().cpu().numpy()
        return l2norm(emb)


def build_encoder(kind: str = "auto", savedir: str | None = None) -> SpeakerEncoder:
    if kind in {"auto", "ecapa"}:
        try:
            return EcapaEncoder(savedir)
        except Exception as exc:
            if kind == "ecapa":
                raise
            log.info("ECAPA unavailable (%s); using MFCC statistics encoder", exc)
    return MFCCStatsEncoder()
