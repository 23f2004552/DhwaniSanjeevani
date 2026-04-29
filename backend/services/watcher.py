"""
backend/services/watcher.py
============================
Polls the recordings folder every POLL_INTERVAL seconds.
Any new *_heartbeat.wav files are ingested and queued for analysis.
"""
from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime
from pathlib import Path

from sqlalchemy import select

from backend.config import RECORDINGS_DIR, POLL_INTERVAL
from backend.database import AsyncSessionLocal, Recording
from backend.services.analyzer import run_analysis

log = logging.getLogger("dhwani.watcher")

# Pattern: <unix_timestamp>_heartbeat.wav
_WAV_PATTERN = re.compile(r"^(\d+)_heartbeat\.wav$", re.IGNORECASE)

# Also accept plain .wav uploads
_ANY_WAV = re.compile(r"\.wav$", re.IGNORECASE)


def _parse_timestamp(filename: str) -> datetime:
    m = _WAV_PATTERN.match(filename)
    if m:
        try:
            return datetime.utcfromtimestamp(int(m.group(1)))
        except (ValueError, OSError):
            pass
    return datetime.utcnow()


async def _ingest_file(path: Path) -> None:
    """
    Insert a new Recording row and trigger analysis.
    Skipped if the filename already exists in the database.
    """
    async with AsyncSessionLocal() as session:
        existing = await session.execute(
            select(Recording).where(Recording.filename == path.name)
        )
        if existing.scalar_one_or_none():
            return   # already known

        ts = _parse_timestamp(path.name)
        rec = Recording(
            filename  = path.name,
            filepath  = str(path),
            timestamp = ts,
            analysis_status = "pending",
            created_at = datetime.utcnow(),
        )
        session.add(rec)
        await session.commit()
        await session.refresh(rec)
        log.info("[Watcher] New file: %s (id=%d)", path.name, rec.id)

        # Run analysis in the same session (background task)
        await run_analysis(rec, session)


async def watch_recordings_folder() -> None:
    """
    Infinite loop. Run as an asyncio background task.
    """
    RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    log.info("[Watcher] Monitoring: %s (interval=%ds)", RECORDINGS_DIR, POLL_INTERVAL)

    while True:
        try:
            wav_files = [
                p for p in RECORDINGS_DIR.iterdir()
                if p.is_file() and _ANY_WAV.search(p.name)
            ]
            tasks = [_ingest_file(p) for p in wav_files]
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)
        except Exception as exc:
            log.exception("[Watcher] Error during scan: %s", exc)

        await asyncio.sleep(POLL_INTERVAL)
