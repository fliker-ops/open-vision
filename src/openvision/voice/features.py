"""Pure-NumPy speech features (no torch needed): pre-emphasis, log-mel and MFCC."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float32]


def _hz_to_mel(hz: NDArray[np.float64] | float) -> NDArray[np.float64]:
    return 2595.0 * np.log10(1.0 + np.asarray(hz) / 700.0)


def _mel_to_hz(mel: NDArray[np.float64]) -> NDArray[np.float64]:
    return 700.0 * (10 ** (mel / 2595.0) - 1.0)


def mel_filterbank(sr: int, n_fft: int, n_mels: int, fmin: float = 20.0,
                   fmax: float | None = None) -> NDArray[np.float64]:
    fmax = fmax or sr / 2
    mels = np.linspace(_hz_to_mel(fmin), _hz_to_mel(fmax), n_mels + 2)
    bins = np.floor((n_fft + 1) * _mel_to_hz(mels) / sr).astype(int)
    fb = np.zeros((n_mels, n_fft // 2 + 1))
    for i in range(1, n_mels + 1):
        left, center, right = bins[i - 1], bins[i], bins[i + 1]
        for k in range(left, center):
            fb[i - 1, k] = (k - left) / max(center - left, 1)
        for k in range(center, right):
            fb[i - 1, k] = (right - k) / max(right - center, 1)
    return fb


def frame_signal(x: FloatArray, frame: int, hop: int) -> FloatArray:
    if len(x) < frame:
        x = np.pad(x, (0, frame - len(x)))
    n = 1 + (len(x) - frame) // hop
    idx = np.arange(frame)[None, :] + hop * np.arange(n)[:, None]
    return x[idx]


def log_mel(audio: FloatArray, sr: int = 16000, n_mels: int = 40, win_ms: float = 25,
            hop_ms: float = 10) -> FloatArray:
    audio = np.asarray(audio, dtype=np.float32)
    audio = np.append(audio[0], audio[1:] - 0.97 * audio[:-1])  # pre-emphasis
    frame = int(sr * win_ms / 1000)
    hop = int(sr * hop_ms / 1000)
    n_fft = 1 << (frame - 1).bit_length()
    frames = frame_signal(audio, frame, hop) * np.hamming(frame)
    power = np.abs(np.fft.rfft(frames, n_fft)) ** 2 / n_fft
    mel = power @ mel_filterbank(sr, n_fft, n_mels).T
    return np.log(mel + 1e-10).astype(np.float32)


def dct_matrix(n_in: int, n_out: int) -> NDArray[np.float64]:
    k = np.arange(n_out)[:, None]
    n = np.arange(n_in)[None, :]
    m = np.cos(np.pi / n_in * (n + 0.5) * k) * np.sqrt(2.0 / n_in)
    m[0] /= np.sqrt(2)
    return m


def mfcc(audio: FloatArray, sr: int = 16000, n_mfcc: int = 20, n_mels: int = 40) -> FloatArray:
    lm = log_mel(audio, sr, n_mels)
    return (lm @ dct_matrix(n_mels, n_mfcc).T).astype(np.float32)


def deltas(feat: FloatArray, width: int = 2) -> FloatArray:
    padded = np.pad(feat, ((width, width), (0, 0)), mode="edge")
    denom = 2 * sum(i * i for i in range(1, width + 1))
    out = sum(i * (padded[width + i: len(feat) + width + i]
                   - padded[width - i: len(feat) + width - i]) for i in range(1, width + 1))
    return (np.asarray(out) / denom).astype(np.float32)


def energy_mask(audio: FloatArray, sr: int = 16000, hop_ms: float = 10, win_ms: float = 25,
                rel_db: float = 35.0) -> NDArray[np.bool_]:
    """True for frames within ``rel_db`` of the loudest frame (drops silence)."""
    frame = int(sr * win_ms / 1000)
    hop = int(sr * hop_ms / 1000)
    frames = frame_signal(np.asarray(audio, dtype=np.float32), frame, hop)
    db = 10 * np.log10(np.mean(frames ** 2, axis=1) + 1e-12)
    return db > db.max() - rel_db
