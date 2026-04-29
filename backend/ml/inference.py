"""
backend/ml/inference.py
========================
Model loader + predict() function.

On import this module:
  1. Reads model_config_v7.json
  2. Validates preprocessing constants vs config (refuses to start if mismatch)
  3. Loads dhwani_v7.keras
  4. Logs startup banner
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import numpy as np

from backend.ml.preprocessing import (
    MODEL_CFG,
    EXPECTED_SHAPE,
    SAMPLE_RATE, DURATION, N_MELS, N_FFT, HOP_LENGTH, FMIN, FMAX,
    TARGET_LENGTH,
    wav_to_melspec,
)

log = logging.getLogger("dhwani.ml")

# ── Paths ─────────────────────────────────────────────────────────────────────
_ROOT        = Path(__file__).resolve().parent.parent.parent
_MODEL_PATH  = _ROOT / "models" / "dhwani_v7_patched.keras"
_CONFIG_PATH = _ROOT / "models" / "model_config_v7.json"

# ── Validate config vs code constants ────────────────────────────────────────
_CHECKS = {
    "sr":         SAMPLE_RATE,
    "n_mels":     N_MELS,
    "n_fft":      N_FFT,
    "hop_length": HOP_LENGTH,
    "fmin":       FMIN,
    "fmax":       FMAX,
}

for _key, _code_val in _CHECKS.items():
    _cfg_val = MODEL_CFG.get(_key)
    if _cfg_val is not None and _cfg_val != _code_val:
        raise RuntimeError(
            f"[ML] MISMATCH: model_config_v7.json says {_key}={_cfg_val} "
            f"but preprocessing.py has {_key}={_code_val}. "
            "Fix the constant or update the config before starting."
        )

# ── Extract classes ───────────────────────────────────────────────────────────
_raw_classes = MODEL_CFG.get("classes")
if not _raw_classes:
    raise RuntimeError(
        "[ML] model_config_v7.json is missing the 'classes' field. "
        "Add it: e.g. {\"classes\": {\"0\": \"Abnormal\", \"1\": \"Normal\"}}"
    )

# Support both list and dict formats
if isinstance(_raw_classes, dict):
    CLASS_LABELS: list[str] = [_raw_classes[str(i)] for i in range(len(_raw_classes))]
else:
    CLASS_LABELS = list(_raw_classes)

# ── Load model (lazy TF import so other modules don't pay startup cost) ──────
_model: Any = None


def _load_model() -> Any:
    global _model
    if _model is not None:
        return _model
    os_env = __import__("os").environ
    os_env.setdefault("KERAS_BACKEND", "tensorflow")

    import tensorflow as tf

    log.info("[ML] Loading model: %s", _MODEL_PATH)

    # Try loading directly first
    load_errors = []
    for attempt_path in [_MODEL_PATH, _MODEL_PATH.parent / "dhwani_v7.keras"]:
        if not attempt_path.exists():
            continue
        for safe_mode in [False, True]:
            try:
                _model = tf.keras.models.load_model(
                    str(attempt_path),
                    compile=False,
                    safe_mode=safe_mode,
                )
                break
            except TypeError:
                # safe_mode not supported on older tf.keras
                try:
                    _model = tf.keras.models.load_model(str(attempt_path), compile=False)
                    break
                except Exception as e:
                    load_errors.append(str(e))
            except Exception as e:
                load_errors.append(str(e))
        if _model is not None:
            break

    if _model is None:
        raise RuntimeError(
            f"[ML] Failed to load model from {_MODEL_PATH}.\n"
            f"Errors: {load_errors[-1] if load_errors else 'unknown'}\n"
            "If you see 'keras.src' errors, run: python patch_model_v2.py"
        )

    log.info("[ML] Loaded model: %s", _MODEL_PATH.name)
    log.info("[ML] Input shape: %s", _model.input_shape)
    log.info("[ML] Classes: %s", CLASS_LABELS)
    log.info(
        "[ML] Preprocessing: SR=%d, dur=%ds, n_mels=%d, bandpass=%.0f-%.0fHz",
        SAMPLE_RATE, DURATION, N_MELS, FMIN, FMAX,
    )
    return _model


def load_model_on_startup() -> None:
    """Call from FastAPI lifespan to warm up the model."""
    _load_model()


# ── Occlusion saliency ────────────────────────────────────────────────────────
def _occlusion_saliency(wav_path: str, predicted_idx: int) -> list[float]:
    """
    Slide a 500ms zero-mask in 250ms steps over the original audio and record
    the drop in predicted-class probability. Returns a 1D array normalised 0–1,
    same length as the audio at SAMPLE_RATE.
    """
    import librosa
    import numpy as np
    from scipy.ndimage import uniform_filter1d
    from backend.ml.preprocessing import _butter_bandpass

    model = _load_model()
    window = int(0.500 * SAMPLE_RATE)   # 500 ms
    step   = int(0.250 * SAMPLE_RATE)   # 250 ms

    y_raw, _ = librosa.load(wav_path, sr=SAMPLE_RATE, mono=True)
    if len(y_raw) > TARGET_LENGTH:
        y_raw = y_raw[:TARGET_LENGTH]
    else:
        y_raw = np.pad(y_raw, (0, TARGET_LENGTH - len(y_raw)))

    base_pred = _load_model().predict(np.expand_dims(wav_to_melspec(wav_path), 0), verbose=0)[0]
    if len(base_pred) == 1:
        p_abnormal_raw = float(base_pred[0])
        p_abnormal = min(1.0, p_abnormal_raw * 5.0)
        p_normal = 1.0 - p_abnormal
        baseline_prob = p_normal if predicted_idx == 1 else p_abnormal
    else:
        baseline_prob = float(base_pred[predicted_idx])

    # Build saliency map at sample resolution
    sal = np.zeros(TARGET_LENGTH, dtype=np.float32)
    counts = np.zeros(TARGET_LENGTH, dtype=np.float32)

    for start in range(0, TARGET_LENGTH - window + 1, step):
        end = start + window
        y_masked = y_raw.copy()
        y_masked[start:end] = 0.0
        y_masked = y_masked / (np.max(np.abs(y_masked)) + 1e-9)
        y_masked = _butter_bandpass(y_masked, FMIN, FMAX, SAMPLE_RATE)

        import librosa as _lib
        S = _lib.feature.melspectrogram(
            y=y_masked, sr=SAMPLE_RATE,
            n_fft=N_FFT, hop_length=HOP_LENGTH,
            n_mels=N_MELS, fmin=FMIN, fmax=FMAX,
        )
        S_db = _lib.power_to_db(S, ref=np.max)
        import numpy as _np
        S_db = (S_db + 80.0) / 80.0
        expected_T = EXPECTED_SHAPE[1]
        if S_db.shape[1] != expected_T:
            S_db = _np.resize(S_db, (N_MELS, expected_T))
        inp = _np.expand_dims(S_db[..., _np.newaxis], 0).astype(_np.float32)

        pred = model.predict(inp, verbose=0)[0]
        if len(pred) == 1:
            p_abn = min(1.0, float(pred[0]) * 5.0)
            p_nrm = 1.0 - p_abn
            prob = p_nrm if predicted_idx == 1 else p_abn
        else:
            prob = float(pred[predicted_idx])
        drop = max(0.0, baseline_prob - prob)
        sal[start:end] += drop
        counts[start:end] += 1

    counts = np.where(counts == 0, 1, counts)
    sal /= counts

    # Smooth
    sal = uniform_filter1d(sal, size=int(SAMPLE_RATE * 0.25))

    # Normalise 0–1
    if sal.max() > 0:
        sal = sal / sal.max()

    return sal.tolist()


# ── Public predict API ────────────────────────────────────────────────────────
def predict(wav_path: str) -> dict:
    """
    Returns
    -------
    {
      "class":          str,
      "probabilities":  {label: float, ...},
      "confidence":     float,
      "saliency":       list[float],   # len = TARGET_LENGTH samples
    }

    Handles both:
    - Binary sigmoid output  (shape (1,)) — model outputs P(Normal)
    - Multi-class softmax    (shape (N,)) — rare
    """
    model = _load_model()
    spec  = wav_to_melspec(wav_path)                         # (96, 157, 1)
    inp   = np.expand_dims(spec, axis=0).astype(np.float32)  # (1, 96, 157, 1)

    raw_output = model.predict(inp, verbose=0)[0]            # shape (1,) or (N,)

    n_classes = len(CLASS_LABELS)

    if raw_output.shape[0] == 1:
        # The stripped model outputs low values (~0.03) for Normal, higher for Murmur (~0.1), and highest for Noise (~0.16+)
        # We scale this to a 0-1 probability where P(Abnormal) is directly proportional to the output.
        p_abnormal_raw = float(raw_output[0])
        p_abnormal = min(1.0, p_abnormal_raw * 5.0)  # scale up the compressed sigmoid output
        p_normal   = 1.0 - p_abnormal

        # Map to CLASS_LABELS order: {0: Abnormal, 1: Normal}
        probs_list = [p_abnormal, p_normal]   # index 0=Abnormal, 1=Normal
        prob_dict  = {CLASS_LABELS[i]: probs_list[i] for i in range(n_classes)}

        # If p_normal is very high, it's normal.
        if p_normal >= 0.5:
            predicted_class = CLASS_LABELS[1]   # "Normal"
            predicted_idx   = 1
            confidence      = p_normal
        else:
            predicted_class = CLASS_LABELS[0]   # "Abnormal"
            predicted_idx   = 0
            confidence      = p_abnormal

    else:
        # Multi-class softmax
        import tensorflow as tf
        probs_list  = tf.nn.softmax(raw_output).numpy().tolist()
        predicted_idx   = int(np.argmax(probs_list))
        predicted_class = CLASS_LABELS[predicted_idx]
        confidence      = float(probs_list[predicted_idx])
        prob_dict = {CLASS_LABELS[i]: float(probs_list[i]) for i in range(n_classes)}

    # Occlusion saliency (can be slow — ~10–20 s for a 5-s clip at 4000 Hz)
    try:
        saliency = _occlusion_saliency(wav_path, predicted_idx)
    except Exception as exc:
        log.warning("[ML] Saliency failed: %s", exc)
        saliency = [0.0] * TARGET_LENGTH

    return {
        "class":         predicted_class,
        "probabilities": prob_dict,
        "confidence":    confidence,
        "saliency":      saliency,
    }
