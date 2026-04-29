# ============================================================
# script/utils/signal_processing.py
# Audio preprocessing + mel-spectrogram for Dhwani-Sanjeevani
# ============================================================

import numpy as np
import librosa
import librosa.display
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from scipy.signal import butter, filtfilt
import io
import base64
import tempfile
import os

SAMPLE_RATE = 4000
DURATION    = 5
N_MELS      = 96
HOP_LENGTH  = 128
N_FFT       = 512
FMIN        = 25
FMAX        = 400
IMG_SIZE    = (224, 224)


def butter_bandpass_filter(signal, lowcut=FMIN, highcut=FMAX, fs=SAMPLE_RATE, order=4):
    nyq  = 0.5 * fs
    low  = max(lowcut  / nyq, 1e-6)
    high = min(highcut / nyq, 1 - 1e-6)
    b, a = butter(order, [low, high], btype='band')
    return filtfilt(b, a, signal)


def load_audio_from_bytes(audio_bytes, sr=SAMPLE_RATE):
    """Write bytes to a named temp file so librosa can load reliably."""
    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name
    try:
        y, _ = librosa.load(tmp_path, sr=sr, mono=True)
    finally:
        os.unlink(tmp_path)
    return y


def load_and_preprocess(filepath_or_bytes, sr=SAMPLE_RATE, duration=DURATION):
    if isinstance(filepath_or_bytes, str):
        y, _ = librosa.load(filepath_or_bytes, sr=sr, mono=True)
    elif isinstance(filepath_or_bytes, bytes):
        y = load_audio_from_bytes(filepath_or_bytes, sr=sr)
    else:
        y = load_audio_from_bytes(filepath_or_bytes.read(), sr=sr)

    target_len = sr * duration
    y = y[:target_len] if len(y) > target_len else np.pad(y, (0, target_len - len(y)))
    y = y / (np.max(np.abs(y)) + 1e-9)
    y = butter_bandpass_filter(y)
    return y


def generate_mel_spectrogram_array(audio_signal, sr=SAMPLE_RATE):
    mel = librosa.feature.melspectrogram(
        y=audio_signal, sr=sr, n_mels=N_MELS,
        n_fft=N_FFT, hop_length=HOP_LENGTH, fmin=FMIN, fmax=FMAX
    )
    return librosa.power_to_db(mel, ref=np.max)


def spectrogram_to_base64_with_prediction(mel_db, label, confidence, prob):
    """
    Two-panel PNG (base64): mel-spectrogram + prediction result panel.
    Colors: Normal → green, Abnormal → red, Uncertain → orange
    """
    COLOR_MAP = {'Normal': '#2ecc71', 'Abnormal': '#e74c3c', 'Uncertain': '#f39c12'}
    RISK_MAP  = {'Normal': 'Low Risk', 'Abnormal': 'High Risk', 'Uncertain': 'Uncertain — Re-examine'}
    color = COLOR_MAP.get(label, '#f39c12')
    risk  = RISK_MAP.get(label, 'Unknown')

    fig, axes = plt.subplots(1, 2, figsize=(12, 4), facecolor='#0d1117')
    fig.patch.set_facecolor('#0d1117')

    # Left: Mel-spectrogram
    axes[0].set_facecolor('#0d1117')
    img = librosa.display.specshow(
        mel_db, sr=SAMPLE_RATE, hop_length=HOP_LENGTH,
        fmin=FMIN, fmax=FMAX, x_axis='time', y_axis='mel',
        ax=axes[0], cmap='magma'
    )
    cbar = plt.colorbar(img, ax=axes[0], format='%+2.0f dB')
    cbar.ax.yaxis.set_tick_params(color='white')
    plt.setp(cbar.ax.yaxis.get_ticklabels(), color='white')
    axes[0].set_title('Mel-Spectrogram  (25–400 Hz)', color='white', fontsize=12, fontweight='bold', pad=10)
    axes[0].set_xlabel('Time (s)', color='#aaa')
    axes[0].set_ylabel('Frequency (Hz)', color='#aaa')
    axes[0].tick_params(colors='#aaa')
    for spine in axes[0].spines.values():
        spine.set_edgecolor('#333')

    # Right: Prediction panel
    axes[1].set_facecolor('#161b22')
    for spine in axes[1].spines.values():
        spine.set_edgecolor('#30363d')

    axes[1].text(0.5, 0.74, label,        ha='center', va='center', fontsize=34, fontweight='bold', color=color, transform=axes[1].transAxes)
    axes[1].text(0.5, 0.56, risk,         ha='center', va='center', fontsize=13, color=color, alpha=0.85, transform=axes[1].transAxes)
    axes[1].text(0.5, 0.41, f'Confidence:  {confidence * 100:.1f}%', ha='center', va='center', fontsize=14, color='#cccccc', transform=axes[1].transAxes)

    bx, by, bw, bh = 0.12, 0.28, 0.76, 0.055
    axes[1].add_patch(mpatches.FancyBboxPatch((bx, by), bw, bh, boxstyle='round,pad=0.01', transform=axes[1].transAxes, facecolor='#30363d', zorder=2, linewidth=0))
    axes[1].add_patch(mpatches.FancyBboxPatch((bx, by), bw * confidence, bh, boxstyle='round,pad=0.01', transform=axes[1].transAxes, facecolor=color, zorder=3, linewidth=0, alpha=0.9))
    axes[1].text(0.5, 0.14, f'Score: {prob:.4f}   |   Threshold: 0.2143', ha='center', va='center', fontsize=9, color='#555555', transform=axes[1].transAxes)
    axes[1].set_title('Prediction', color='white', fontsize=12, fontweight='bold', pad=10)
    axes[1].axis('off')

    plt.suptitle('Dhwani-Sanjeevani  •  Heart Sound Analysis', color='#8b949e', fontsize=10, y=1.01)
    plt.tight_layout()

    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=130, bbox_inches='tight', facecolor='#0d1117')
    plt.close()
    buf.seek(0)
    return base64.b64encode(buf.read()).decode('utf-8')


def audio_to_model_input(filepath_or_bytes):
    """
    Returns (model_input_array, mel_db, placeholder_b64).
    model_input_array shape: (1, N_MELS, T, 1)
    """
    y      = load_and_preprocess(filepath_or_bytes)
    mel_db = generate_mel_spectrogram_array(y)

    mel_norm    = (mel_db - mel_db.min()) / (mel_db.max() - mel_db.min() + 1e-9)
    model_input = mel_norm[..., np.newaxis][np.newaxis, ...].astype(np.float32)

    b64_plot = spectrogram_to_base64_with_prediction(mel_db, '', 0, 0)
    return model_input, mel_db, b64_plot
