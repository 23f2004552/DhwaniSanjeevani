"""
backend/dsp/spectrogram.py
===========================
Generates spectrogram PNGs served to the frontend.
Uses the same mel parameters as training so "what you see = what the AI sees".
"""
from __future__ import annotations

import io
from pathlib import Path

import librosa
import librosa.display
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from backend.config import SPEC_CACHE_DIR
from backend.ml.preprocessing import wav_to_melspec_full, SAMPLE_RATE, HOP_LENGTH, FMIN, FMAX, N_MELS


def generate_spectrogram_png(wav_path: str | Path, recording_id: int) -> Path:
    """
    Renders the mel-spectrogram of wav_path and saves it as
    {SPEC_CACHE_DIR}/{recording_id}.png.

    Uses the identical mel parameters as training (fmin=FMIN, fmax=FMAX,
    n_mels=N_MELS) so the user sees exactly what the AI sees.
    """
    out_path = SPEC_CACHE_DIR / f"{recording_id}.png"

    S_db = wav_to_melspec_full(str(wav_path))   # (N_MELS, T) in dB

    fig, ax = plt.subplots(figsize=(10, 3.5), facecolor="#0d1117")
    ax.set_facecolor("#0d1117")

    img = librosa.display.specshow(
        S_db,
        sr=SAMPLE_RATE,
        hop_length=HOP_LENGTH,
        x_axis="time",
        y_axis="mel",
        fmin=FMIN,
        fmax=FMAX,
        cmap="viridis",
        ax=ax,
    )

    ax.set_title(f"Mel-Spectrogram ({FMIN}–{FMAX} Hz)", color="#c9d1d9", fontsize=11, pad=6)
    ax.set_xlabel("Time (s)", color="#8b949e", fontsize=9)
    ax.set_ylabel("Frequency (Hz)", color="#8b949e", fontsize=9)
    ax.tick_params(colors="#8b949e", labelsize=8)
    for spine in ax.spines.values():
        spine.set_edgecolor("#30363d")

    cbar = fig.colorbar(img, ax=ax, fraction=0.04, pad=0.02)
    cbar.ax.tick_params(colors="#8b949e", labelsize=7)
    cbar.set_label("dB", color="#8b949e", fontsize=8)
    cbar.outline.set_edgecolor("#30363d")

    plt.tight_layout(pad=0.4)
    plt.savefig(str(out_path), dpi=130, bbox_inches="tight", facecolor="#0d1117")
    plt.close(fig)

    return out_path
