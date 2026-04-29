"""
backend/ml/preprocessing.py
============================
wav_to_melspec(path) — canonical preprocessing pipeline.
Must match training EXACTLY (model_config_v7.json is the source of truth).
"""
from __future__ import annotations

import json
from pathlib import Path

import librosa
import numpy as np
from scipy.signal import butter, filtfilt

# ── Load config ──────────────────────────────────────────────────────────────
_CONFIG_PATH = Path(__file__).resolve().parent.parent.parent / "models" / "model_config_v7.json"
with open(_CONFIG_PATH) as _f:
    MODEL_CFG = json.load(_f)

# ── Canonical constants (from config) ───────────────────────────────────────
SAMPLE_RATE: int = MODEL_CFG["sr"]            # 4000
DURATION:    int = MODEL_CFG["duration"]       # 5  (seconds)
N_MELS:      int = MODEL_CFG["n_mels"]         # 96
N_FFT:       int = MODEL_CFG["n_fft"]          # 512
HOP_LENGTH:  int = MODEL_CFG["hop_length"]     # 128
FMIN:       float = MODEL_CFG["fmin"]          # 25
FMAX:       float = MODEL_CFG["fmax"]          # 500
BANDPASS = (FMIN, FMAX)

TARGET_LENGTH: int = SAMPLE_RATE * DURATION    # 20 000

# ── Input shape that the model expects (from config) ────────────────────────
# model_config_v7.json "input_shape": [96, 157, 1]
EXPECTED_SHAPE: tuple = tuple(MODEL_CFG["input_shape"])   # (96, 157, 1)


def _butter_bandpass(y: np.ndarray, lowcut: float, highcut: float, fs: int, order: int = 4) -> np.ndarray:
    nyq = 0.5 * fs
    lo, hi = lowcut / nyq, highcut / nyq
    b, a = butter(order, [lo, hi], btype="band")
    return filtfilt(b, a, y).astype(np.float32)


def wav_to_melspec(path: str | Path) -> np.ndarray:
    """
    Canonical preprocessing pipeline (must match training exactly).

    Steps
    -----
    1. Load with librosa at sr=SAMPLE_RATE (resamples if needed).
    2. Standardise duration to DURATION seconds (truncate / zero-pad).
    3. Peak-normalise.
    4. Butterworth bandpass order-4 [FMIN, FMAX] Hz.
    5. Mel-spectrogram (n_fft, hop_length, n_mels, fmin, fmax).
    6. Convert to dB (ref=np.max).
    7. Resize to EXPECTED_SHAPE if time-axis differs.
    8. Return shape (96, T, 1) — ready to be batch-expanded.

    Returns
    -------
    np.ndarray  shape=(N_MELS, T, 1) dtype=float32
    """
    y, _ = librosa.load(str(path), sr=SAMPLE_RATE, mono=True)

    # ── 2. Fix duration ──────────────────────────────────────────────────────
    if len(y) > TARGET_LENGTH:
        y = y[:TARGET_LENGTH]
    elif len(y) < TARGET_LENGTH:
        y = np.pad(y, (0, TARGET_LENGTH - len(y)), mode="constant")

    # ── 3. Peak-normalise ───────────────────────────────────────────────────
    y = y / (np.max(np.abs(y)) + 1e-9)

    # ── 4. Bandpass ─────────────────────────────────────────────────────────
    y = _butter_bandpass(y, FMIN, FMAX, SAMPLE_RATE, order=4)

    # ── 5. Mel-spectrogram ──────────────────────────────────────────────────
    S = librosa.feature.melspectrogram(
        y=y, sr=SAMPLE_RATE,
        n_fft=N_FFT, hop_length=HOP_LENGTH,
        n_mels=N_MELS, fmin=FMIN, fmax=FMAX,
    )

    # ── 6. dB ───────────────────────────────────────────────────────────────
    S_db = librosa.power_to_db(S, ref=np.max)   # values ≤ 0
    S_db = (S_db + 80.0) / 80.0                 # normalize to [0, 1] for patched model

    # ── 7. Resize time axis to match expected shape ──────────────────────────
    expected_T = EXPECTED_SHAPE[1]   # 157
    if S_db.shape[1] != expected_T:
        # Use numpy resize (wraps or truncates)
        S_db = np.resize(S_db, (N_MELS, expected_T))

    # ── 8. Add channel dim ───────────────────────────────────────────────────
    out = S_db[..., np.newaxis].astype(np.float32)  # (96, 157, 1)
    return out


def wav_to_melspec_full(path: str | Path) -> np.ndarray:
    """
    Same pipeline but does NOT resize the time axis.
    Used for *display* (spectrogram PNG) so the image shows the real duration.
    Returns shape (N_MELS, T_actual).
    """
    y, _ = librosa.load(str(path), sr=SAMPLE_RATE, mono=True)
    if len(y) > TARGET_LENGTH:
        y = y[:TARGET_LENGTH]
    elif len(y) < TARGET_LENGTH:
        y = np.pad(y, (0, TARGET_LENGTH - len(y)), mode="constant")

    y = y / (np.max(np.abs(y)) + 1e-9)
    y = _butter_bandpass(y, FMIN, FMAX, SAMPLE_RATE, order=4)

    S = librosa.feature.melspectrogram(
        y=y, sr=SAMPLE_RATE,
        n_fft=N_FFT, hop_length=HOP_LENGTH,
        n_mels=N_MELS, fmin=FMIN, fmax=FMAX,
    )
    return librosa.power_to_db(S, ref=np.max).astype(np.float32)
