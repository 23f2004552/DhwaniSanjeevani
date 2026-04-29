"""
tests/test_preprocessing.py
============================
Unit tests for the canonical preprocessing pipeline.
Run with:  python -m pytest tests/ -v
"""
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.io.wavfile import write as wav_write

# ── Ensure project root is on sys.path ────────────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.ml.preprocessing import (
    wav_to_melspec,
    EXPECTED_SHAPE,
    N_MELS,
    SAMPLE_RATE,
)


@pytest.fixture(scope="session")
def sample_wav(tmp_path_factory):
    """Synthesises a minimal heart-sound WAV for testing."""
    tmp = tmp_path_factory.mktemp("audio")
    path = tmp / "test_heart.wav"

    rng = np.random.default_rng(0)
    duration = 5      # seconds — matches model duration
    n = SAMPLE_RATE * duration
    t = np.arange(n) / SAMPLE_RATE

    # Simulated S1/S2 pulses
    sig = np.zeros(n, dtype=np.float32)
    for beat_start in np.arange(0, 5, 60 / 70):
        i0 = int(beat_start * SAMPLE_RATE)
        i1 = min(i0 + int(0.06 * SAMPLE_RATE), n)
        sig[i0:i1] += np.sin(np.linspace(0, np.pi, i1 - i0)) * 0.8

    sig += rng.normal(0, 0.02, n)
    sig = (sig / np.max(np.abs(sig)) * 30000).astype(np.int16)
    wav_write(str(path), SAMPLE_RATE, sig)
    return str(path)


def test_output_shape(sample_wav):
    """Output shape must match model.input_shape[1:]."""
    spec = wav_to_melspec(sample_wav)
    assert spec.shape == EXPECTED_SHAPE, (
        f"Expected {EXPECTED_SHAPE}, got {spec.shape}"
    )


def test_mel_values_are_db(sample_wav):
    """
    After power_to_db(ref=np.max), values must be ≤ 0
    (maximum is exactly 0 dB, everything else is negative).
    """
    spec = wav_to_melspec(sample_wav)
    # Channel dim is last; strip it for the check
    S_db = spec[..., 0]
    assert S_db.max() <= 1.0, f"Max value should be ≈0 dB, got {S_db.max()}"
    assert S_db.min() < -10.0, f"Min value should be significantly negative (dB), got {S_db.min()}"


def test_n_mels_rows(sample_wav):
    """First dimension must equal N_MELS."""
    spec = wav_to_melspec(sample_wav)
    assert spec.shape[0] == N_MELS, (
        f"Expected {N_MELS} mel bands, got {spec.shape[0]}"
    )


def test_dtype_float32(sample_wav):
    """Output must be float32 for TensorFlow inference."""
    spec = wav_to_melspec(sample_wav)
    assert spec.dtype == np.float32, f"Expected float32, got {spec.dtype}"


def test_no_nan_inf(sample_wav):
    """Spectrogram must not contain NaN or Inf."""
    spec = wav_to_melspec(sample_wav)
    assert not np.any(np.isnan(spec)), "NaN values detected in spectrogram"
    assert not np.any(np.isinf(spec)), "Inf values detected in spectrogram"
