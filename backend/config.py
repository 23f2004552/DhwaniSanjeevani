"""
Central configuration for Dhwani-Sanjeevani backend.
All values are read from the .env file at project root.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# ── Resolve project root (.env lives there) ─────────────────────────────────
_HERE = Path(__file__).resolve().parent          # backend/
_ROOT = _HERE.parent                              # project root

load_dotenv(_ROOT / ".env")

# ── Recordings folder (configurable) ────────────────────────────────────────
RECORDINGS_DIR = Path(
    os.environ.get("RECORDINGS_DIR", str(_ROOT / "samples"))
)

# ── SQLite DB ────────────────────────────────────────────────────────────────
DATABASE_URL: str = os.environ.get(
    "DATABASE_URL", f"sqlite+aiosqlite:///{_ROOT / 'dhwani.db'}"
)

# ── Model paths ──────────────────────────────────────────────────────────────
MODEL_PATH   = Path(os.environ.get("MODEL_PATH",   str(_ROOT / "models" / "dhwani_v7_patched.keras")))
MODEL_CONFIG = Path(os.environ.get("MODEL_CONFIG", str(_ROOT / "models" / "model_config_v7.json")))

# ── CORS ─────────────────────────────────────────────────────────────────────
FRONTEND_ORIGIN: str = os.environ.get("FRONTEND_ORIGIN", "http://localhost:3000")

# ── Polling interval for file-watcher (seconds) ──────────────────────────────
POLL_INTERVAL: int = int(os.environ.get("POLL_INTERVAL", "5"))

# ── Spectrogram cache dir ─────────────────────────────────────────────────────
SPEC_CACHE_DIR = Path(os.environ.get("SPEC_CACHE_DIR", str(_ROOT / "backend" / "cache" / "spectrograms")))
SPEC_CACHE_DIR.mkdir(parents=True, exist_ok=True)
