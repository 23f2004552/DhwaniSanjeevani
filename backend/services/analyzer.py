"""
backend/services/analyzer.py
==============================
Orchestrates the full analysis pipeline for a single WAV file:
  1. DSP analysis  (BPM, HRV, S1/S2 peaks, vitals)
  2. Spectrogram PNG generation
  3. AI inference  (classification + saliency)
  4. Persist results to SQLite
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import Recording
from backend.dsp.analysis import analyze_recording
from backend.dsp.spectrogram import generate_spectrogram_png
from backend.ml.inference import predict

log = logging.getLogger("dhwani.analyzer")


class _NumpyEncoder(json.JSONEncoder):
    """Converts numpy scalars to native Python types before JSON serialisation."""
    def default(self, obj):
        import numpy as np
        if isinstance(obj, (np.integer,)):
            return int(obj)
        if isinstance(obj, (np.floating,)):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return super().default(obj)


def _to_json(obj) -> str:
    return json.dumps(obj, cls=_NumpyEncoder)


async def run_analysis(recording: Recording, session: AsyncSession) -> None:
    """
    Runs the complete pipeline in-process.
    Call from a background task so the HTTP response isn't blocked.
    """
    path = Path(recording.filepath)

    try:
        recording.analysis_status = "running"
        await session.commit()

        # ── 1. DSP ─────────────────────────────────────────────────────────
        log.info("[Analyzer] DSP → %s", path.name)
        dsp = analyze_recording(str(path))

        recording.duration_s       = dsp["duration_s"]
        recording.sample_rate      = dsp["sample_rate"]
        recording.bpm              = dsp["bpm"]
        recording.hrv_rmssd        = dsp["hrv_rmssd"]
        recording.hrv_sdnn         = dsp["hrv_sdnn"]
        recording.s1_s2_ratio      = dsp["s1_s2_ratio"]
        recording.systole_ms       = dsp["systole_ms"]
        recording.diastole_ms      = dsp["diastole_ms"]
        recording.dominant_freq_hz = dsp["dominant_freq_hz"]
        recording.s1_peaks_json    = _to_json(dsp["s1_peaks"])
        recording.s2_peaks_json    = _to_json(dsp["s2_peaks"])
        recording.signal_quality   = dsp.get("signal_quality")
        recording.signal_label     = dsp.get("signal_label")

        await session.commit()

        # ── 2. Spectrogram PNG ─────────────────────────────────────────────
        log.info("[Analyzer] Spectrogram → %s", path.name)
        spec_path = generate_spectrogram_png(path, recording.id)
        recording.spectrogram_path = str(spec_path)
        await session.commit()

        # ── 3. AI inference ─────────────────────────────────────────────────
        log.info("[Analyzer] AI inference → %s", path.name)
        try:
            ai = predict(str(path))
            recording.ai_class              = ai["class"]
            recording.ai_confidence         = ai["confidence"]
            recording.ai_probabilities_json = _to_json(ai["probabilities"])
            recording.ai_saliency_json      = _to_json(ai["saliency"])
        except Exception as ai_exc:
            log.warning("[Analyzer] AI inference failed (model may not be loaded): %s", ai_exc)
            recording.ai_class      = "Unavailable"
            recording.ai_confidence = None

        recording.analysis_status = "done"
        await session.commit()
        log.info(
            "[Analyzer] Done: %s → %s (%.0f%%)",
            path.name,
            recording.ai_class or "N/A",
            (recording.ai_confidence or 0) * 100,
        )

    except Exception as exc:
        log.exception("[Analyzer] ✗ %s", path.name)
        recording.analysis_status = "error"
        recording.error_message   = str(exc)
        try:
            await session.commit()
        except Exception:
            await session.rollback()
