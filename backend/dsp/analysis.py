"""
backend/dsp/analysis.py
========================
Heart-sound DSP pipeline with signal quality gating.
If the recording doesn't contain real cardiac signal, all metrics return 0
and signal_quality = "no_signal" so the frontend can show a clear warning.
"""
from __future__ import annotations
import logging
from pathlib import Path
import numpy as np
from scipy.io.wavfile import read as wav_read
from scipy.signal import butter, filtfilt, find_peaks, medfilt, sosfiltfilt

log = logging.getLogger("dhwani.dsp")

BPM_MIN        = 30.0
BPM_MAX        = 220.0
RR_MIN_MS      = 60_000.0 / BPM_MAX
RR_MAX_MS      = 60_000.0 / BPM_MIN
SYSTOLE_MIN_MS = 150.0
SYSTOLE_MAX_MS = 500.0

# Quality gate threshold (0–100). Below this → no cardiac signal detected.
QUALITY_THRESHOLD = 30


def _bandpass(sig, lo, hi, fs, order=4):
    nyq = 0.5 * fs
    sos = butter(order, [max(lo/nyq, 0.001), min(hi/nyq, 0.999)], btype="band", output="sos")
    return sosfiltfilt(sos, sig.astype(np.float64))


def _normalise(sig):
    peak = np.max(np.abs(sig))
    return sig / peak if peak > 1e-9 else sig


def _envelope(sig, fs, smooth_ms=80.0):
    win = max(5, int((smooth_ms / 1000.0) * fs))
    rms = np.sqrt(np.convolve(sig**2, np.ones(win)/win, mode="same") + 1e-12)
    return rms


def signal_quality_score(audio: np.ndarray, fs: int) -> tuple[int, str]:
    """
    Returns (score 0-100, label) — whether the recording has real cardiac signal.

    Four independent tests:

    1. CARDIAC SNR — cardiac band energy vs full band energy
    2. PERIODICITY — autocorrelation peak at a physiological beat rate
    3. PEAK REGULARITY — coefficient of variation of inter-beat intervals
    4. BURST RATIO — heart sounds are SHORT bursts; noise/hum is CONTINUOUS.
       Real cardiac signal: peak-to-RMS ratio is HIGH (beats stand out).
       Idle noise or 50Hz hum: signal is continuous → low peak/RMS ratio.
    """
    # ── Bandpass to cardiac band ──────────────────────────────────────────────
    y = _bandpass(audio, 25.0, 120.0, fs)

    # ── Test 1: Cardiac SNR ───────────────────────────────────────────────────
    y_full   = _bandpass(audio, 5.0, min(900.0, fs*0.45), fs)
    e_cardiac = float(np.mean(y**2))
    e_full    = float(np.mean(y_full**2))
    snr_ratio = e_cardiac / (e_full + 1e-12)
    # Heart: > 0.85 of energy in cardiac band
    # Broadband noise / table taps: snr_ratio typically < 0.60
    if snr_ratio > 0.80:
        snr_score = 25
    elif snr_ratio < 0.40:
        snr_score = 0
    else:
        snr_score = int((snr_ratio - 0.40) / 0.40 * 25)

    # ── Test 2: Burst ratio (crest factor) ────────────────────────────────────
    # Heart sounds are impulsive bursts. Crest factor = peak / RMS.
    # High crest (>4) → impulsive bursts = likely heart sounds.
    # Low crest (<3) → continuous signal = noise/hum.
    rms  = float(np.sqrt(np.mean(y**2) + 1e-12))
    peak = float(np.max(np.abs(y)))
    crest = peak / (rms + 1e-9)
    # Real heart sound recordings: crest factor typically 5–20
    # 50 Hz sine hum: crest factor ≈ 1.41 (theoretical sine)
    # White noise: crest factor ≈ 3–4
    burst_score = int(min(25, max(0, (crest - 2.0) / 10.0 * 25)))

    # ── Test 3: Periodicity via autocorrelation ───────────────────────────────
    # Heart sound bursts are periodic. We must compute AC on the *envelope*, 
    # not the raw audio, because the phase of the cardiac sound bursts is random.
    env = _envelope(_normalise(y), fs, smooth_ms=80.0)
    # MUST subtract mean, otherwise flat continuous noise has AC ~ 1.0!
    env_zm = env - np.mean(env)
    env_norm = env_zm / (np.max(np.abs(env_zm)) + 1e-12)
    n  = len(env_norm)
    ac = np.correlate(env_norm, env_norm, mode="full")[n-1:]
    ac = ac / (ac[0] + 1e-12)

    lag_min = int(RR_MIN_MS / 1000.0 * fs)
    lag_max = min(int(RR_MAX_MS / 1000.0 * fs), len(ac)-1)

    if lag_max > lag_min:
        peak_ac = float(np.max(ac[lag_min:lag_max]))
        # Heart: autocorrelation peak > 0.35 (highly periodic envelope)
        # White noise: near 0
        ac_score = int(min(25, max(0, (peak_ac - 0.15) / 0.35 * 25)))
    else:
        ac_score = 0

    # ── Test 4: Peak regularity ───────────────────────────────────────────────
    env      = _envelope(_normalise(y), fs, smooth_ms=80.0)
    min_dist = int((RR_MIN_MS / 1000.0) * fs)
    peaks, _ = find_peaks(env, distance=min_dist)

    if len(peaks) >= 3:
        heights   = env[peaks]
        # Only discard the bottom 25% of tiny peaks to avoid dropping valid S2s
        threshold = np.percentile(heights, 25)
        peaks     = peaks[heights >= threshold]

    if len(peaks) >= 3:
        rr_samples = np.diff(peaks).astype(float)
        cv = float(np.std(rr_samples) / (np.mean(rr_samples) + 1e-9))
        # Low CV (< 0.25) = regular heartbeat
        # High CV (> 0.60) = random noise events
        reg_score = int(min(25, max(0, (0.65 - cv) / 0.60 * 25)))
    else:
        reg_score = 0

    total = snr_score + burst_score + ac_score + reg_score

    # ── Hard Rhythm Gate ──────────────────────────────────────────────────────
    # A heartbeat MUST be rhythmic. Random desk thumps can have high SNR/Burst,
    # but they will fail AC (periodicity) and Reg (regularity).
    if ac_score + reg_score < 10:
        total = min(total, 25)  # Cap below threshold so it fails

    log.debug("[Quality] SNR=%d Burst=%d AC=%d Reg=%d Total=%d crest=%.1f snr_ratio=%.2f",
              snr_score, burst_score, ac_score, reg_score, total, crest, snr_ratio)

    if total >= QUALITY_THRESHOLD:
        label = "good" if total >= 60 else "fair"
    else:
        label = "no_signal"

    return total, label


def _detect_heartbeats(audio, fs, duration_s):
    y = _bandpass(audio, 25.0, min(120.0, fs*0.45), fs)
    y = medfilt(y, kernel_size=5).astype(np.float64)
    y = _normalise(y)
    env = _envelope(y, fs, smooth_ms=80.0)
    min_dist = int((RR_MIN_MS / 1000.0) * fs)
    peaks, _ = find_peaks(env, distance=min_dist)
    if len(peaks) == 0:
        return np.array([], dtype=int)
    heights   = env[peaks]
    threshold = np.percentile(heights, 60)
    return peaks[heights >= threshold]


def _rr_to_bpm(s1_peaks, fs):
    if len(s1_peaks) < 2:
        return 0.0, []
    rr_ms = np.array([(s1_peaks[i+1]-s1_peaks[i])*1000.0/fs
                      for i in range(len(s1_peaks)-1)])
    rr_valid = rr_ms[(rr_ms >= RR_MIN_MS) & (rr_ms <= RR_MAX_MS)]
    if len(rr_valid) == 0:
        return 0.0, []
    med      = np.median(rr_valid)
    rr_clean = rr_valid[(rr_valid >= 0.60*med) & (rr_valid <= 1.40*med)]
    if len(rr_clean) == 0:
        rr_clean = rr_valid
    return round(60_000.0/float(np.mean(rr_clean)), 1), rr_clean.tolist()


def _split_s1_s2(beat_peaks, fs):
    if len(beat_peaks) < 2:
        return list(beat_peaks.astype(int)), []
    s1 = list(beat_peaks.astype(int))
    s2 = []
    for i in range(len(s1)-1):
        ws = s1[i] + int(0.150*fs)
        we = min(s1[i] + int(0.500*fs), s1[i] + int(0.60*(s1[i+1]-s1[i])))
        if we > ws:
            s2.append(ws + (we-ws)//2)
    return s1, s2


def _compute_hrv(rr_ms):
    if len(rr_ms) < 2:
        return 0.0, 0.0
    arr   = np.array(rr_ms, dtype=np.float64)
    rmssd = float(np.sqrt(np.mean(np.diff(arr)**2)))
    sdnn  = float(np.std(arr, ddof=1))
    return round(rmssd, 2), round(sdnn, 2)


def _empty_result(fs, duration_s, quality_score, quality_label):
    """Returns a zeroed-out result when no cardiac signal is detected."""
    return {
        "duration_s":       round(float(duration_s), 2),
        "sample_rate":      int(fs),
        "bpm":              0.0,
        "hrv_rmssd":        0.0,
        "hrv_sdnn":         0.0,
        "s1_s2_ratio":      0.0,
        "systole_ms":       0.0,
        "diastole_ms":      0.0,
        "dominant_freq_hz": 0.0,
        "s1_peaks":         [],
        "s2_peaks":         [],
        "signal_quality":   quality_score,
        "signal_label":     quality_label,  # "no_signal" | "fair" | "good"
    }


def analyze_recording(filepath: str | Path) -> dict:
    filepath   = Path(filepath)
    fs, raw    = wav_read(str(filepath))
    if raw.ndim > 1:
        raw = raw[:, 0]
    audio      = raw.astype(np.float64)
    duration_s = len(audio) / fs

    # ── Signal quality gate ───────────────────────────────────────────────────
    quality_score, quality_label = signal_quality_score(audio, fs)

    if quality_label == "no_signal":
        log.info("[DSP] %s — quality too low (%d/100), skipping cardiac metrics",
                 filepath.name, quality_score)
        return _empty_result(fs, duration_s, quality_score, quality_label)

    # ── Beat detection ────────────────────────────────────────────────────────
    beat_peaks         = _detect_heartbeats(audio, fs, duration_s)
    s1_peaks, s2_peaks = _split_s1_s2(beat_peaks, fs)

    bpm, rr_clean        = _rr_to_bpm(s1_peaks, fs)
    hrv_rmssd, hrv_sdnn  = _compute_hrv(rr_clean)

    # ── S1/S2 ratio ───────────────────────────────────────────────────────────
    s1_s2_ratio = 0.0
    s1_idx = [i for i in s1_peaks if 0 <= i < len(audio)]
    s2_idx = [i for i in s2_peaks if 0 <= i < len(audio)]
    if s1_idx and s2_idx:
        s2_amp = float(np.mean(np.abs(audio[s2_idx])))
        if s2_amp > 1e-9:
            s1_s2_ratio = round(float(np.mean(np.abs(audio[s1_idx]))) / s2_amp, 3)

    # ── Systole / Diastole ────────────────────────────────────────────────────
    systole_ms = diastole_ms = 0.0
    if len(s1_peaks) >= 2 and s2_peaks:
        sys_list, dia_list = [], []
        n = min(len(s1_peaks), len(s2_peaks))
        for i in range(n):
            gap = (s2_peaks[i] - s1_peaks[i]) * 1000.0 / fs
            if SYSTOLE_MIN_MS <= gap <= SYSTOLE_MAX_MS:
                sys_list.append(gap)
            if i+1 < len(s1_peaks):
                d = (s1_peaks[i+1] - s2_peaks[i]) * 1000.0 / fs
                if 100 < d < 2000:
                    dia_list.append(d)
        if sys_list:
            systole_ms  = round(float(np.median(sys_list)), 1)
        if dia_list:
            diastole_ms = round(float(np.median(dia_list)), 1)

    # ── Dominant frequency ────────────────────────────────────────────────────
    y_bp  = _bandpass(audio, 20.0, min(500.0, fs*0.45), fs)
    freqs = np.fft.rfftfreq(len(y_bp), d=1.0/fs)
    mag   = np.abs(np.fft.rfft(y_bp))
    dominant_freq_hz = round(float(freqs[np.argmax(mag)]), 1)

    return {
        "duration_s":       round(float(duration_s), 2),
        "sample_rate":      int(fs),
        "bpm":              float(bpm),
        "hrv_rmssd":        float(hrv_rmssd),
        "hrv_sdnn":         float(hrv_sdnn),
        "s1_s2_ratio":      float(s1_s2_ratio),
        "systole_ms":       float(systole_ms),
        "diastole_ms":      float(diastole_ms),
        "dominant_freq_hz": float(dominant_freq_hz),
        "s1_peaks":         [int(x) for x in s1_peaks],
        "s2_peaks":         [int(x) for x in s2_peaks],
        "signal_quality":   quality_score,
        "signal_label":     quality_label,
    }
