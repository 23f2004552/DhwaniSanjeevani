"""
SQLAlchemy ORM models + async database setup.
Uses SQLite via aiosqlite for zero-config local development.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Optional

from sqlalchemy import String, Float, Integer, Text, DateTime, JSON
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from backend.config import DATABASE_URL


# ── Engine & Session ─────────────────────────────────────────────────────────
engine = create_async_engine(DATABASE_URL, echo=False, future=True)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


# ── Base ─────────────────────────────────────────────────────────────────────
class Base(DeclarativeBase):
    pass


# ── Recording model ──────────────────────────────────────────────────────────
class Recording(Base):
    __tablename__ = "recordings"

    id: Mapped[int]               = mapped_column(Integer, primary_key=True, autoincrement=True)
    filename: Mapped[str]         = mapped_column(String(512), unique=True, nullable=False)
    filepath: Mapped[str]         = mapped_column(Text, nullable=False)
    timestamp: Mapped[datetime]   = mapped_column(DateTime, nullable=False)
    duration_s: Mapped[float]     = mapped_column(Float, nullable=True)
    sample_rate: Mapped[int]      = mapped_column(Integer, nullable=True)

    # ── DSP vitals ────────────────────────────────────────────
    bpm: Mapped[Optional[float]]           = mapped_column(Float, nullable=True)
    hrv_rmssd: Mapped[Optional[float]]     = mapped_column(Float, nullable=True)
    hrv_sdnn: Mapped[Optional[float]]      = mapped_column(Float, nullable=True)
    s1_s2_ratio: Mapped[Optional[float]]   = mapped_column(Float, nullable=True)
    systole_ms: Mapped[Optional[float]]    = mapped_column(Float, nullable=True)
    diastole_ms: Mapped[Optional[float]]   = mapped_column(Float, nullable=True)
    dominant_freq_hz: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # ── Peak data (JSON arrays) ────────────────────────────────
    s1_peaks_json: Mapped[Optional[str]]   = mapped_column(Text, nullable=True)  # list[int] sample indices
    s2_peaks_json: Mapped[Optional[str]]   = mapped_column(Text, nullable=True)

    # ── AI classification ─────────────────────────────────────
    ai_class: Mapped[Optional[str]]        = mapped_column(String(64), nullable=True)
    ai_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ai_probabilities_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_saliency_json: Mapped[Optional[str]]      = mapped_column(Text, nullable=True)

    # ── Spectrogram cache path ────────────────────────────────
    spectrogram_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # ── Status ────────────────────────────────────────────────
    analysis_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # ── Signal quality ────────────────────────────────────────
    signal_quality: Mapped[Optional[int]]  = mapped_column(Integer, nullable=True)   # 0–100
    signal_label:   Mapped[Optional[str]]  = mapped_column(String(32), nullable=True) # good/fair/no_signal

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    # ── Helpers ───────────────────────────────────────────────
    def s1_peaks(self) -> list[int]:
        return json.loads(self.s1_peaks_json) if self.s1_peaks_json else []

    def s2_peaks(self) -> list[int]:
        return json.loads(self.s2_peaks_json) if self.s2_peaks_json else []

    def ai_probabilities(self) -> dict:
        return json.loads(self.ai_probabilities_json) if self.ai_probabilities_json else {}

    def ai_saliency(self) -> list[float]:
        return json.loads(self.ai_saliency_json) if self.ai_saliency_json else []

    def to_dict(self) -> dict:
        return {
            "id":               self.id,
            "filename":         self.filename,
            "timestamp":        self.timestamp.isoformat() + "Z" if self.timestamp else None,
            "duration_s":       self.duration_s,
            "sample_rate":      self.sample_rate,
            "bpm":              self.bpm,
            "hrv_rmssd":        self.hrv_rmssd,
            "hrv_sdnn":         self.hrv_sdnn,
            "s1_s2_ratio":      self.s1_s2_ratio,
            "systole_ms":       self.systole_ms,
            "diastole_ms":      self.diastole_ms,
            "dominant_freq_hz": self.dominant_freq_hz,
            "s1_peaks":         self.s1_peaks(),
            "s2_peaks":         self.s2_peaks(),
            "ai_class":         self.ai_class,
            "ai_confidence":    self.ai_confidence,
            "ai_probabilities": self.ai_probabilities(),
            "ai_saliency":      self.ai_saliency(),
            "analysis_status":  self.analysis_status,
            "error_message":    self.error_message,
            "signal_quality":   self.signal_quality,
            "signal_label":     self.signal_label,
        }


# ── DB lifecycle ─────────────────────────────────────────────────────────────
async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db() -> AsyncSession:   # type: ignore[return]
    async with AsyncSessionLocal() as session:
        yield session
