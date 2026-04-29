import os
os.environ["KERAS_BACKEND"] = "tensorflow"
import keras
import tensorflow as tf
from flask import Flask
import io
import json
import os
import sys
import uuid
from datetime import datetime
from functools import wraps
from pathlib import Path
import base64
import tensorflow as tf
from dotenv import load_dotenv
from flask import Flask, g, jsonify, request
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from itsdangerous import BadSignature, BadTimeSignature, URLSafeTimedSerializer
from sqlalchemy import Text, Integer, Float, ForeignKey, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
import tensorflow as tf



# ── Paths ─────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
UPLOAD_DIR = BASE_DIR / "uploads"
READINGS_DIR = UPLOAD_DIR / "readings"
MODEL_PATH = PROJECT_DIR / "models" / "dhwani_v7_patched.keras"
MODEL_CONFIG = PROJECT_DIR / "models" / "model_config_v7.json"

load_dotenv(PROJECT_DIR / ".env")

DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is not set. Check your .env file.")

UPLOAD_DIR.mkdir(exist_ok=True)
READINGS_DIR.mkdir(exist_ok=True)

# ── DB Setup ──────────────────────────────────────────────────────────
class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)

class Doctor(Base):
    __tablename__ = "doctors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    specialization: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(Text, nullable=False)

    readings: Mapped[list["Reading"]] = relationship(
        "Reading", back_populates="doctor", cascade="all, delete-orphan", lazy="select"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "specialization": self.specialization,
            "created_at": self.created_at,
        }


class Reading(Base):
    __tablename__ = "readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    doctor_id: Mapped[int] = mapped_column(Integer, ForeignKey("doctors.id"), nullable=False)

    patient_name: Mapped[str] = mapped_column(Text, nullable=False)
    original_filename: Mapped[str] = mapped_column(Text, nullable=False)   # ✅ ADD THIS

    prediction: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    raw_probability: Mapped[float] = mapped_column(Float, nullable=False)
    risk_level: Mapped[str] = mapped_column(Text, nullable=False)
    recommendation: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[str] = mapped_column(Text, nullable=False)

    doctor: Mapped["Doctor"] = relationship("Doctor", back_populates="readings")

# ── Flask App ─────────────────────────────────────────────────────────
app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("APP_SECRET_KEY", "dev-secret")
app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE_URL
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

CORS(app)
db.init_app(app)

serializer = URLSafeTimedSerializer(app.config["SECRET_KEY"], salt="auth")

# ── Model Load ────────────────────────────────────────────────────────
print("Loading model from:", MODEL_PATH)

print("🔍 Loading model from:", MODEL_PATH)

try:
    model = tf.keras.models.load_model(
        MODEL_PATH,
        compile=False
    )
    print("✅ Model loaded successfully")
except Exception as e:
    print("❌ Model load failed:", repr(e))
    model = None

# ── DB Init ───────────────────────────────────────────────────────────
with app.app_context():
    db.create_all()

# ── Auth Helpers ──────────────────────────────────────────────────────
def create_token(doctor_id):
    return serializer.dumps({"doctor_id": doctor_id})

def decode_token(token):
    try:
        return serializer.loads(token, max_age=36000)["doctor_id"]
    except:
        return None

def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return jsonify({"error": "Unauthorized"}), 401

        doctor_id = decode_token(header.split(" ")[1])
        doctor = db.session.get(Doctor, doctor_id)

        if not doctor:
            return jsonify({"error": "Unauthorized"}), 401

        g.current_doctor = doctor
        return func(*args, **kwargs)
    return wrapper

# ── Routes ────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return jsonify({
        "status": "ok",
        "model_loaded": model is not None
    })

# 🔥 FIXED REGISTER
@app.post("/auth/register")
def register():
    data = request.get_json(silent=True) or {}

    try:
        full_name = data.get("full_name", "").strip()
        email = data.get("email", "").strip().lower()
        password = data.get("password", "")
        specialization = data.get("specialization")
        if specialization:
            specialization = specialization.strip()
        else:
            specialization = None

        if not full_name or not email or not password:
            return jsonify({"error": "Missing required fields"}), 400

        if len(password) < 6:
            return jsonify({"error": "Password must be at least 6 characters"}), 400

        # ✅ FIXED
        if db.session.query(Doctor).filter_by(email=email).first():
            return jsonify({"error": "Email already exists"}), 409

        doctor = Doctor(
            full_name=full_name,
            email=email,
            password_hash=generate_password_hash(password),
            specialization=specialization,
            created_at=datetime.utcnow().isoformat()
        )

        db.session.add(doctor)
        db.session.commit()

        return jsonify({
            "doctor": doctor.to_dict(),
            "token": create_token(doctor.id)
        }), 201

    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Email already exists"}), 409

    except Exception as e:
        db.session.rollback()
        print("REGISTER ERROR:", e)
        return jsonify({"error": str(e)}), 500


@app.post("/auth/login")
def login():
    data = request.get_json(silent=True) or {}

    doctor = db.session.query(Doctor).filter_by(email=data.get("email")).first()

    if not doctor or not check_password_hash(doctor.password_hash, data.get("password")):
        return jsonify({"error": "Invalid credentials"}), 401

    return jsonify({
        "doctor": doctor.to_dict(),
        "token": create_token(doctor.id)
    })

@app.get("/auth/me")
@login_required
def get_current_doctor():
    return jsonify({
        "doctor": g.current_doctor.to_dict()
    })

@app.post("/predict")
@login_required
def predict():
    try:
        if "audio_file" not in request.files:
            return jsonify({"error": "No audio file provided"}), 400

        file = request.files["audio_file"]
        if file.filename == "":
            return jsonify({"error": "Empty file"}), 400

        if model is None:
            return jsonify({"error": "Model not loaded"}), 500

        import librosa
        import numpy as np
        import io
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import librosa.display
        import base64

        audio_bytes = file.read()
        patient_name = request.form.get("patient_name", "Unknown")

        # ── Step 1: Load audio ─────────────────────────────
        y, sr = librosa.load(io.BytesIO(audio_bytes), sr=4000)

        # ── Step 2: Mel Spectrogram ────────────────────────
        mel = librosa.feature.melspectrogram(
            y=y,
            sr=sr,
            n_mels=96,
            n_fft=1024,
            hop_length=64,
            fmin=25,
            fmax=400
        )

        # 🔥 Visualization version (DO NOT resize)
        mel_db_vis = librosa.power_to_db(mel, ref=np.max, top_db=80)

        # ── Step 3: Model input ────────────────────────────
        mel_db = np.resize(mel_db_vis, (96, 157))

        mel_db = (mel_db - np.mean(mel_db)) / (np.std(mel_db) + 1e-6)

        input_tensor = mel_db[..., np.newaxis]
        input_tensor = np.expand_dims(input_tensor, axis=0)

        print("Input shape:", input_tensor.shape)

        # ── Step 4: Prediction ─────────────────────────────
        preds = model.predict(input_tensor, verbose=0)

        if preds.shape[-1] == 1:
            probability = float(preds[0][0])
        else:
            probability = float(preds[0][1])

        label = "Abnormal" if probability >= 0.5 else "Normal"
        confidence = round(abs(probability - 0.5) * 2 * 100, 2)

        # ── Step 5: Risk logic ─────────────────────────────
        if probability < 0.4:
            risk_level = "Low"
            recommendation = "Normal condition. No immediate action needed."
        elif probability < 0.7:
            risk_level = "Medium"
            recommendation = "Monitor symptoms and consider consulting a doctor."
        else:
            risk_level = "High"
            recommendation = "Immediate medical attention recommended."

        # ── Step 6: BEAUTIFUL Spectrogram (Image 2 style) ─────────────
        fig = plt.figure(figsize=(8, 3), facecolor="#0f1117")
        ax = fig.add_axes([0.08, 0.15, 0.65, 0.75])

        img = librosa.display.specshow(
            mel_db_vis,   # 🔥 IMPORTANT: original, not resized
            sr=sr,
            hop_length=64,
            x_axis="time",
            y_axis="mel",
            cmap="magma",
            fmin=25,
            fmax=400,
            ax=ax
        )

        ax.set_facecolor("#0f1117")
        ax.set_title("Mel-Spectrogram (25–400 Hz)", color="white", fontsize=12, weight="bold")
        ax.set_xlabel("Time (s)", color="lightgray")
        ax.set_ylabel("Frequency (Hz)", color="lightgray")
        ax.tick_params(colors="lightgray", labelsize=8)

        cbar = fig.colorbar(img, ax=ax, fraction=0.046, pad=0.02)
        cbar.ax.tick_params(colors="lightgray", labelsize=8)
        cbar.outline.set_edgecolor("#444")

        buf = io.BytesIO()
        plt.savefig(buf, format="png", dpi=120, facecolor="#0f1117", bbox_inches="tight")
        plt.close(fig)
        buf.seek(0)

        spectrogram_base64 = base64.b64encode(buf.read()).decode("utf-8")

        # ── Step 7: Save DB ────────────────────────────────
        reading = Reading(
            doctor_id=g.current_doctor.id,
            patient_name=patient_name,
            original_filename=file.filename,
            prediction=label,
            confidence=confidence,
            raw_probability=probability,
            risk_level=risk_level,
            recommendation=recommendation,
            created_at=datetime.utcnow().isoformat(),
        )

        db.session.add(reading)
        db.session.commit()

        return jsonify({
            "reading_id": reading.id,
            "prediction": label,
            "confidence": confidence,
            "probability": probability,
            "risk_level": risk_level,
            "recommendation": recommendation,
            "spectrogram": spectrogram_base64,
        })

    except Exception as e:
        db.session.rollback()
        print("PREDICT ERROR:", e)
        return jsonify({"error": str(e)}), 500

@app.get("/readings")
@login_required
def get_readings():
    readings = db.session.query(Reading).filter_by(
        doctor_id=g.current_doctor.id
    ).all()

    return jsonify([
        {
            "id": r.id,
            "patient_name": r.patient_name,
            "prediction": r.prediction,
            "confidence": r.confidence,
            "raw_probability": r.raw_probability,   # ✅ MUST be here
            "risk_level": r.risk_level,
            "created_at": r.created_at
        }
        for r in readings
    ])

@app.get("/model_info")
def model_info():
    return jsonify({
        "roc_auc": 0.9478,
        "accuracy": 0.86,
        "n_mels": 96,
        "sr": 4000
    })

# ── Run ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)