"""
backend/services/recorder.py
==============================
Runs the exact DSP chain from the original stethoscope recorder script.
Called by the /api/record endpoint in a thread-pool so it doesn't block
the async event loop.
"""
import logging
import os
import time
from pathlib import Path

import numpy as np
from scipy.io.wavfile import write as wav_write
from scipy.signal import butter, filtfilt, iirnotch, medfilt

from backend.config import RECORDINGS_DIR

log = logging.getLogger("dhwani.recorder")

# ── DSP helpers (identical to original recorder script) ──────────────────────

def _bandpass_filter(data, lowcut: float, highcut: float, fs: int, order: int = 4):
    """Isolates the 20–200 Hz cardiac acoustic window."""
    nyq = 0.5 * fs
    b, a = butter(order, [lowcut / nyq, highcut / nyq], btype="band")
    return filtfilt(b, a, data)


def _notch_filter(data, target_freq: float, fs: int, quality_factor: int = 30):
    """Surgically removes a specific electrical frequency."""
    nyq = 0.5 * fs
    b, a = iirnotch(target_freq / nyq, quality_factor)
    return filtfilt(b, a, data)


def _normalize_signal(data):
    """Scales audio to the maximum 16-bit limit without clipping."""
    max_amp = np.max(np.abs(data))
    if max_amp > 0:
        return (data / max_amp) * 32000
    return data


# ── Progress callback type ────────────────────────────────────────────────────
# Callable[[str, int], None]  →  (message, percent 0–100)


def record_and_save(
    port: str = "COM6",
    baud: int = 250000,
    seconds: int = 10,
    rate: int = 2000,
    normalize: bool = True,
    volume_boost: float = 1.0,
    progress_cb=None,
) -> dict:
    """
    Blocking call — run inside run_in_executor().

    Parameters
    ----------
    port        : Serial port (e.g. "COM6")
    baud        : Baud rate (250000)
    seconds     : Duration of recording (10)
    rate        : Sample rate in Hz (2000)
    normalize   : Auto-scale volume
    volume_boost: Multiplier after normalization
    progress_cb : optional callable(message: str, pct: int)

    Returns
    -------
    {"filename": str, "filepath": str, "duration_s": int}
    """
    import serial  # lazy import — not needed if recording is never triggered

    def _cb(msg: str, pct: int):
        log.info("[Recorder] %s (%d%%)", msg, pct)
        if progress_cb:
            progress_cb(msg, pct)

    # ── 1. Open serial port ───────────────────────────────────────────────────
    _cb(f"Connecting to {port} @ {baud} baud…", 0)
    try:
        ser = serial.Serial(port, baud, timeout=seconds + 5)
    except serial.SerialException as exc:
        raise RuntimeError(f"Cannot open {port}: {exc}") from exc

    # ── 2. Read raw bytes ─────────────────────────────────────────────────────
    bytes_to_read = rate * 2 * seconds          # 16-bit PCM → 2 bytes/sample
    _cb(f"Recording {seconds}s on {port}…", 5)
    raw = ser.read(bytes_to_read)
    ser.close()

    if len(raw) < bytes_to_read:
        raise RuntimeError(
            f"Incomplete read: expected {bytes_to_read} bytes, got {len(raw)}. "
            "Check that the stethoscope is streaming."
        )

    _cb("Recording complete. Applying DSP…", 55)

    # ── 3. Decode & DC removal ────────────────────────────────────────────────
    audio = np.frombuffer(raw, dtype=np.int16).astype(np.float64)
    audio -= np.mean(audio)                     # remove DC offset

    # ── 4. Despike (kill vertical digital impulse noise) ─────────────────────
    audio = medfilt(audio, kernel_size=5)

    # ── 5. Harmonic notch (50 Hz mains hum + overtones) ──────────────────────
    _cb("Notch filtering mains hum…", 65)
    for freq in [50.0, 100.0, 150.0, 200.0]:
        audio = _notch_filter(audio, freq, rate)

    # ── 6. Cardiac bandpass (20–200 Hz) ──────────────────────────────────────
    _cb("Bandpass filtering (20–200 Hz)…", 75)
    audio = _bandpass_filter(audio, 20.0, 200.0, rate)

    # ── 7. Normalize + boost + clip ───────────────────────────────────────────
    if normalize:
        audio = _normalize_signal(audio)
    audio = np.clip(audio * volume_boost, -32768, 32767)

    # ── 8. Save to recordings folder ─────────────────────────────────────────
    _cb("Saving WAV file…", 90)
    out_dir = Path(RECORDINGS_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)

    recording_id = str(int(time.time()))
    filename = f"{recording_id}_heartbeat.wav"
    filepath = out_dir / filename

    wav_write(str(filepath), rate, np.int16(audio))
    _cb(f"Saved → {filename}", 100)
    log.info("[Recorder] Saved %s", filepath)

    return {
        "filename": filename,
        "filepath": str(filepath),
        "duration_s": seconds,
    }
