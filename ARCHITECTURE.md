
# ARCHITECTURE.md — Dhwani-Sanjeevani DSP & ML Pipeline

## Overview

```
                        ┌──────────────────────┐
   Recorder script      │  Recordings folder    │
   (COM6, 2000 Hz)  ──▶ │  *_heartbeat.wav      │
                        └──────────┬───────────┘
                                   │  (poll every 5s)
                        ┌──────────▼───────────┐
                        │   Folder Watcher      │
                        │  (services/watcher)   │
                        └──────────┬───────────┘
                                   │
                     ┌─────────────▼─────────────┐
                     │    Analysis Orchestrator   │
                     │   (services/analyzer.py)   │
                     └──────┬──────────┬──────────┘
                            │          │
              ┌─────────────▼──┐  ┌────▼─────────────────┐
              │   DSP Pipeline │  │     ML Pipeline        │
              │  (dsp/)        │  │  (ml/)                 │
              └─────────────┬──┘  └────┬─────────────────┘
                            │          │
                     ┌──────▼──────────▼──────┐
                     │     SQLite Database     │
                     │    (recordings table)   │
                     └─────────────────────────┘
                                   │
                     ┌─────────────▼─────────────┐
                     │     FastAPI REST API       │
                     │      (main.py)             │
                     └─────────────┬─────────────┘
                                   │  HTTP + SSE
                     ┌─────────────▼─────────────┐
                     │   Next.js 14 Dashboard     │
                     │   (React + Web Audio API)  │
                     └───────────────────────────┘
```

---

## 1. DSP Pipeline (`backend/dsp/analysis.py`)

### Source Signal
- Recorder outputs 16-bit PCM WAV at **2000 Hz**, 10 seconds
- Pre-filtered: DC removal, median despike, 50/100/150/200 Hz notch, 20–200 Hz bandpass

### S1/S2 Detection
**Algorithm: Shannon Energy Envelope + Peak Picking**

1. **Bandpass filter** the audio at 20–150 Hz (cardiac sounds concentrate here)
2. Compute **Shannon energy**: `SE(t) = -x²(t) log x²(t)`
   - This compresses large amplitudes and amplifies moderate ones — ideal for picking S1/S2 over noise
3. **Smooth** the envelope with a 50 ms sliding window
4. **find_peaks** with minimum 100 ms inter-peak distance and threshold at 30% of maximum
5. **Classify alternating peaks** as S1 (stronger, low-pitched) and S2 (sharper, higher-pitched)

### Vitals Computation

| Vital | Formula |
|---|---|
| BPM | `60000 / mean(S1→S1 intervals ms)` |
| RMSSD | `√( mean(ΔRR²) )` |
| SDNN | `std(RR intervals)` |
| S1/S2 ratio | `mean(|audio[s1_peaks]|) / mean(|audio[s2_peaks]|)` |
| Systole | `mean(S2_sample − S1_sample) × 1000 / fs` |
| Diastole | `mean(next_S1 − S2) × 1000 / fs` |
| Dominant freq | `argmax(|FFT(bandpassed audio)|)` |

---

## 2. ML Preprocessing Pipeline (`backend/ml/preprocessing.py`)

**Must match training exactly** — validated against `model_config_v7.json` at startup.

```
WAV (2000 Hz, 10 s)
        │
        ▼  librosa.load(sr=4000)   ← resample 2000→4000 Hz
        │
        ▼  Pad/truncate to 5 s (20 000 samples)
        │
        ▼  Peak-normalize: y = y / (max|y| + 1e-9)
        │
        ▼  Butterworth bandpass [25–500 Hz], order=4, filtfilt
        │
        ▼  librosa.feature.melspectrogram(
        │      n_fft=512, hop_length=128, n_mels=96,
        │      fmin=25, fmax=500
        │  )
        │
        ▼  librosa.power_to_db(S, ref=np.max)
        │      → values ≤ 0 dB
        │
        ▼  Resize time axis to 157 frames (model input width)
        │
        ▼  Add channel dim → shape (96, 157, 1) float32
        │
        ▼  Model.predict()
```

**Why resample to 4000 Hz?**  
The training data was at 4000 Hz. The recorder outputs 2000 Hz.  
librosa handles the 2× upsampling transparently.

**Why 5 s instead of 10 s?**  
`model_config_v7.json` specifies `duration=5`. The recorder saves 10 s clips;  
we use only the first 5 s for inference, which matches the training regime.

---

## 3. Occlusion Saliency (`backend/ml/inference.py`)

To explain *which part* of the audio drove the prediction:

1. Get baseline probability for the predicted class on the full clip
2. Slide a **500 ms zero-mask** across the waveform in **250 ms steps**
3. For each masked clip: re-run full preprocessing → inference
4. Record `drop = max(0, baseline_prob − masked_prob)`
5. Accumulate drops at each sample position, divide by counts
6. Smooth with 250 ms uniform filter
7. Normalize 0–1 → saliency array, same length as original waveform

The frontend renders this as a **translucent red gradient** overlay on the waveform.

---

## 4. Spectrogram Rendering (`backend/dsp/spectrogram.py`)

The spectrogram PNG shown in the dashboard is generated from **the same mel parameters used for training** (`fmin=25, fmax=500, n_mels=96`). This means users see **exactly what the AI sees** — not a decorative visualization.

Colors: `viridis` colormap on a dark `#0d1117` background.

---

## 5. Stethoscope Modes (Web Audio API)

The browser applies real-time biquad filters to the raw PCM before playback:

| Mode | Lowpass | Highpass | Clinical Use |
|---|---|---|---|
| Bell | 200 Hz | 20 Hz | S3, S4, low murmurs, mitral stenosis |
| Diaphragm | 500 Hz | 100 Hz | S1, S2, most systolic murmurs |
| Extended | 1000 Hz | 20 Hz | Full acoustic range |

Two chained BiquadFilterNodes (highpass + lowpass) per mode.  
A GainNode applies the dB gain slider (0–24 dB). Playback rate controls speed (0.25×–2×).

---

## 6. Database Schema

```sql
recordings (
  id                   INTEGER PRIMARY KEY,
  filename             TEXT UNIQUE,
  filepath             TEXT,
  timestamp            DATETIME,
  duration_s           REAL,
  sample_rate          INTEGER,

  -- Vitals
  bpm                  REAL,
  hrv_rmssd            REAL,
  hrv_sdnn             REAL,
  s1_s2_ratio          REAL,
  systole_ms           REAL,
  diastole_ms          REAL,
  dominant_freq_hz     REAL,

  -- Peaks (JSON)
  s1_peaks_json        TEXT,   -- list of sample indices
  s2_peaks_json        TEXT,

  -- AI
  ai_class             TEXT,
  ai_confidence        REAL,
  ai_probabilities_json TEXT,
  ai_saliency_json      TEXT,   -- downsampled 1D array

  -- Status
  spectrogram_path     TEXT,
  analysis_status      TEXT,    -- pending|running|done|error
  error_message        TEXT,
  created_at           DATETIME
)
```

---

## 7. API Design

| Endpoint | Method | Description |
|---|---|---|
| `/api/recordings` | GET | List all recordings (paginated) |
| `/api/recordings/{id}` | GET | Full analysis JSON |
| `/api/recordings/{id}/audio` | GET | Stream WAV (Range requests supported) |
| `/api/recordings/{id}/spectrogram` | GET | Spectrogram PNG |
| `/api/recordings/{id}/report` | GET | PDF report download |
| `/api/recordings/{id}/waveform` | GET | Downsampled waveform data |
| `/api/analyze/{id}` | POST | Re-run full analysis pipeline |
| `/api/upload` | POST | Upload WAV file |
| `/api/events` | GET | SSE stream (new_recording, analysis_done) |
| `/api/health` | GET | Health check |
