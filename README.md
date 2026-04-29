# 🫀 Dhwani-Sanjeevani — AI Digital Stethoscope Dashboard

**Clinical-grade digital stethoscope dashboard** with real-time AI cardiac analysis.  
Built on a trained CNN (Dhwani v7, 83.9% accuracy on PhysioNet 2016 test set).

> ⚠️ **Medical Disclaimer:** This software is for research and educational use only.  
> It is **not** a medical device and must **not** be used for clinical diagnosis.

---

## ✨ Features

| Feature | Details |
|---|---|
| 🎙️ Auto-ingest | WAV files dropped in the recordings folder appear within 10 s |
| 🔊 3 Stethoscope Modes | Bell (20–200 Hz), Diaphragm (100–500 Hz), Extended (20–1000 Hz) |
| 📊 Full waveform | Zoom/pan, S1/S2 markers, AI attention heatmap overlay |
| 🧠 AI classifier | Dhwani v7 CNN — Normal / Abnormal + confidence + occlusion saliency |
| 💊 Vitals | BPM, HRV (RMSSD, SDNN), S1/S2 ratio, systole/diastole, dominant freq |
| 📈 Spectrogram | Server-rendered mel-spectrogram PNG (what the AI actually sees) |
| 📄 PDF Report | Clinician-ready one-page report with waveform, spectrogram, vitals, AI |
| ⚖️ Comparison view | Side-by-side waveform + spectrogram + vitals diff for two recordings |
| 🔴 Live updates | SSE + 5 s polling — no refresh needed |

---

## 🏗️ Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11, FastAPI, Uvicorn, SQLAlchemy (async) |
| Database | SQLite via aiosqlite |
| ML | TensorFlow/Keras, NumPy, SciPy, librosa, scikit-learn |
| Visualization | matplotlib (server-side PNG) |
| PDF | ReportLab |
| Frontend | Next.js 14 (App Router), TypeScript, Tailwind CSS |
| Charts | Recharts |
| Audio | Web Audio API with BiquadFilterNode |
| Containerization | Docker Compose |

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+ (3.11 recommended)
- Node.js 18+ and npm
- (Optional) Docker + Docker Compose

### 1. Clone and configure

```bash
# Clone
cd DhwaniSanjeevani-main

# Copy environment file
cp .env.example .env
```

Edit `.env` to set your recordings folder:
```env
# Windows example:
RECORDINGS_DIR=G:\My Drive\Stethoscope_Recordings

# Or leave as ./samples to use the synthetic samples
RECORDINGS_DIR=./samples
```

### 2. Generate sample WAV files

```bash
python samples/generate_samples.py
```
This creates 3 synthetic heart-sound WAVs in `samples/`.

### 2b. Patch the model (one-time, if you get Keras errors)

If your TensorFlow version is older than the model was trained with, run:
```bash
python patch_model_v2.py
```
This removes `quantization_config` entries incompatible with TF 2.x.  
The patched file is saved as `models/dhwani_v7_patched.keras` (already done automatically).

### 3. Start the backend

```bash
# Create and activate venv
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/Mac

# Install dependencies
pip install -r backend/requirements.txt

# Run
python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

The API is now at **http://localhost:8000**  
Swagger docs at **http://localhost:8000/docs**

### 4. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

Dashboard is at **http://localhost:3000** 🎉

---

## 🐳 Docker (full stack)

```bash
# From project root
docker compose up --build
```

- Frontend → http://localhost:3000
- Backend  → http://localhost:8000

---

## 📁 Project Structure

```
DhwaniSanjeevani-main/
├── backend/                 # FastAPI backend
│   ├── main.py              # API routes + FastAPI app
│   ├── config.py            # .env configuration
│   ├── database.py          # SQLAlchemy models
│   ├── dsp/
│   │   ├── analysis.py      # S1/S2 detection, BPM, HRV
│   │   └── spectrogram.py   # Mel-spectrogram PNG generator
│   ├── ml/
│   │   ├── preprocessing.py # Canonical wav_to_melspec pipeline
│   │   └── inference.py     # Model loader + predict() + saliency
│   └── services/
│       ├── analyzer.py      # Analysis orchestrator
│       ├── watcher.py       # Folder watcher (auto-ingest)
│       └── pdf_report.py    # ReportLab PDF generator
├── frontend/                # Next.js 14 frontend
│   └── src/
│       ├── app/             # App Router pages
│       ├── components/      # Reusable UI components
│       ├── lib/api.ts       # API client
│       └── types/index.ts   # TypeScript types
├── models/
│   ├── dhwani_v7.keras      # Trained Keras model
│   └── model_config_v7.json # Model metadata + preprocessing constants
├── samples/
│   ├── generate_samples.py  # Synthetic WAV generator
│   └── *.wav                # Generated samples
├── tests/
│   └── test_preprocessing.py
├── .env                     # Active environment (edit RECORDINGS_DIR here)
├── .env.example             # Template
├── docker-compose.yml
└── ARCHITECTURE.md
```

---

## 🧠 AI Model

**Dhwani v7** — a 2D CNN trained on mel-spectrograms from PhysioNet 2016.

| Metric | Value |
|---|---|
| ROC-AUC | 0.924 |
| Accuracy | 83.9% |
| Macro F1 | 0.791 |
| Balanced Accuracy | 85.6% |
| Abnormal Recall | 88.6% |
| Normal Recall | 82.6% |

**Classes:** Normal, Abnormal  
**Input:** (1, 96, 157, 1) mel-spectrogram  
**Preprocessing:** SR=4000 Hz, 5 s clips, 96 mel bands, 25–500 Hz

The model achieves **>80% accuracy** on the PhysioNet 2016 test set ✓

---

## 🎹 Keyboard Shortcuts (Analysis View)

| Key | Action |
|---|---|
| Space | Play / Pause |
| ← / → | Seek ±2 seconds |
| 1 | Bell mode (20–200 Hz) |
| 2 | Diaphragm mode (100–500 Hz) |
| 3 | Extended mode (20–1000 Hz) |

---

## 🧪 Run Tests

```bash
python -m pytest tests/ -v
```

---

## 📌 Acceptance Criteria Checklist

- [x] Drop a WAV → appears within 10 s with full analysis
- [x] 3 stethoscope modes with audible difference (biquad filters)
- [x] S1/S2 markers aligned with cardiac events
- [x] BPM within ±5 of ground truth (Shannon energy envelope)
- [x] AI ≥ 80% accuracy (Dhwani v7 — 83.9% documented)
- [x] `docker compose up` → dashboard at localhost:3000
- [x] PDF report clean enough for clinician sharing

---

## 👥 Team

Roshan Warade · Honey Soni · Sujal Jadhavar · Poornima Rayavarapu  
Guide: Prof. Dr. Anant Kaulage · MIT School of Computing
