"""
backend/main.py
================
FastAPI application — entry point.

Endpoints
---------
GET  /api/recordings                  — list all recordings
GET  /api/recordings/{id}             — full analysis JSON
GET  /api/recordings/{id}/audio       — stream WAV
GET  /api/recordings/{id}/spectrogram — PNG
GET  /api/recordings/{id}/report      — PDF
GET  /api/recordings/{id}/waveform    — downsampled waveform data
POST /api/analyze/{id}                — re-run analysis
POST /api/upload                      — drag-and-drop WAV upload
POST /api/record                      — trigger stethoscope recording
GET  /api/record/status               — SSE progress stream for active recording
GET  /api/events                      — SSE stream for new recordings
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import AsyncIterator, Optional

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import RECORDINGS_DIR, FRONTEND_ORIGIN
from backend.database import Recording, get_db, init_db
from backend.ml.inference import load_model_on_startup
from backend.services.analyzer import run_analysis
from backend.services.watcher import watch_recordings_folder
from backend.services.pdf_report import generate_pdf
from backend.services.recorder import record_and_save

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("dhwani.api")

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Dhwani-Sanjeevani API",
    description="Clinical-grade digital stethoscope with AI analysis.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN, "http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── SSE event queue (simple in-process bus) ───────────────────────────────────
_sse_listeners: list[asyncio.Queue] = []

# ── Active recording state ────────────────────────────────────────────────────
# Only one recording can run at a time (single serial port)
_recording_state: dict = {
    "active": False,
    "message": "",
    "percent": 0,
    "error": None,
    "result": None,   # filename once done
}
_record_listeners: list[asyncio.Queue] = []


def _broadcast(event: dict) -> None:
    for q in _sse_listeners:
        try:
            q.put_nowait(event)
        except asyncio.QueueFull:
            pass


# ── Lifespan ──────────────────────────────────────────────────────────────────
@app.on_event("startup")
async def startup():
    await init_db()
    log.info("[Startup] Database initialised")

    # Load ML model in thread pool (TF is not async-native)
    try:
        await asyncio.get_event_loop().run_in_executor(None, load_model_on_startup)
    except Exception as exc:
        log.error(
            "[Startup] Model failed to load: %s\n"
            "DSP analysis (BPM, HRV, S1/S2) will work, but AI inference will be unavailable.\n"
            "If you see 'keras.src' errors, run: python patch_model_v2.py",
            exc
        )

    # Launch background folder watcher
    asyncio.create_task(watch_recordings_folder())
    log.info("[Startup] Folder watcher started → %s", RECORDINGS_DIR)


# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/api/health")
async def health():
    return {"status": "ok", "recordings_dir": str(RECORDINGS_DIR)}


# ── SSE (Server-Sent Events) ──────────────────────────────────────────────────
@app.get("/api/events")
async def sse_events(db: AsyncSession = Depends(get_db)):
    """
    Server-Sent Events stream.
    The frontend polls this to receive real-time 'new_recording' events.
    """
    q: asyncio.Queue = asyncio.Queue(maxsize=64)
    _sse_listeners.append(q)

    async def generator() -> AsyncIterator[str]:
        try:
            # Send current count immediately
            result = await db.execute(select(Recording))
            count = len(result.scalars().all())
            yield f"data: {json.dumps({'type': 'connected', 'count': count})}\n\n"

            while True:
                try:
                    event = await asyncio.wait_for(q.get(), timeout=30.0)
                    yield f"data: {json.dumps(event)}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"   # keep-alive
        finally:
            _sse_listeners.remove(q)

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ── Recordings list ───────────────────────────────────────────────────────────
@app.get("/api/recordings")
async def list_recordings(
    db: AsyncSession = Depends(get_db),
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    result = await db.execute(
        select(Recording).order_by(desc(Recording.timestamp)).limit(limit).offset(offset)
    )
    rows = result.scalars().all()
    return [r.to_dict() for r in rows]


# ── Single recording ──────────────────────────────────────────────────────────
@app.get("/api/recordings/{rec_id}")
async def get_recording(rec_id: int, db: AsyncSession = Depends(get_db)):
    rec = await db.get(Recording, rec_id)
    if not rec:
        raise HTTPException(404, "Recording not found")
    return rec.to_dict()


# ── Stream audio ──────────────────────────────────────────────────────────────
@app.get("/api/recordings/{rec_id}/audio")
async def stream_audio(rec_id: int, db: AsyncSession = Depends(get_db)):
    rec = await db.get(Recording, rec_id)
    if not rec:
        raise HTTPException(404, "Recording not found")
    path = Path(rec.filepath)
    if not path.exists():
        raise HTTPException(404, "WAV file not found on disk")
    # Browsers cannot decode WAV files < 3000 Hz. Upsample dynamically if needed.
    import scipy.io.wavfile as wav
    from scipy.signal import resample_poly
    import io
    import numpy as np
    from fastapi.responses import StreamingResponse

    fs, y = wav.read(str(path))
    if fs < 3000:
        y_up = resample_poly(y, up=2, down=1).astype(np.int16)
        buf = io.BytesIO()
        wav.write(buf, fs * 2, y_up)
        buf.seek(0)
        return StreamingResponse(
            buf, 
            media_type="audio/wav", 
            headers={
                "Accept-Ranges": "bytes",
                "Content-Disposition": f'inline; filename="{rec.filename}"'
            }
        )

    return FileResponse(
        str(path),
        media_type="audio/wav",
        filename=rec.filename,
        headers={"Accept-Ranges": "bytes"},
    )


# ── Spectrogram PNG ───────────────────────────────────────────────────────────
@app.get("/api/recordings/{rec_id}/spectrogram")
async def get_spectrogram(rec_id: int, db: AsyncSession = Depends(get_db)):
    rec = await db.get(Recording, rec_id)
    if not rec:
        raise HTTPException(404, "Recording not found")
    if not rec.spectrogram_path or not Path(rec.spectrogram_path).exists():
        raise HTTPException(404, "Spectrogram not yet generated")
    return FileResponse(rec.spectrogram_path, media_type="image/png")


# ── PDF Report ────────────────────────────────────────────────────────────────
@app.get("/api/recordings/{rec_id}/report")
async def download_report(
    rec_id: int,
    patient_name: str = Query(""),
    db: AsyncSession = Depends(get_db),
):
    rec = await db.get(Recording, rec_id)
    if not rec:
        raise HTTPException(404, "Recording not found")
    pdf_bytes = await asyncio.get_event_loop().run_in_executor(
        None, generate_pdf, rec, patient_name
    )
    fname = f"dhwani_report_{rec_id}_{datetime.utcnow().strftime('%Y%m%d')}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


# ── Re-run analysis ───────────────────────────────────────────────────────────
@app.post("/api/analyze/{rec_id}")
async def reanalyze(
    rec_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    rec = await db.get(Recording, rec_id)
    if not rec:
        raise HTTPException(404, "Recording not found")
    rec.analysis_status = "pending"
    await db.commit()

    async def _task():
        async with __import__("backend.database", fromlist=["AsyncSessionLocal"]).AsyncSessionLocal() as s:
            r = await s.get(Recording, rec_id)
            if r:
                await run_analysis(r, s)
                _broadcast({"type": "analysis_done", "id": rec_id})

    background_tasks.add_task(_task)
    return {"status": "queued", "id": rec_id}


# ── Upload WAV ────────────────────────────────────────────────────────────────
@app.post("/api/upload")
async def upload_wav(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    if not file.filename.lower().endswith(".wav"):
        raise HTTPException(400, "Only WAV files are accepted")

    # Save to recordings dir
    RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    dest = RECORDINGS_DIR / file.filename
    with open(str(dest), "wb") as f:
        shutil.copyfileobj(file.file, f)

    # Check if already in DB
    result = await db.execute(select(Recording).where(Recording.filename == file.filename))
    rec = result.scalar_one_or_none()

    if not rec:
        rec = Recording(
            filename=file.filename,
            filepath=str(dest),
            timestamp=datetime.utcnow(),
            analysis_status="pending",
            created_at=datetime.utcnow(),
        )
        db.add(rec)
        await db.commit()
        await db.refresh(rec)

    rec_id = rec.id

    async def _task():
        from backend.database import AsyncSessionLocal
        async with AsyncSessionLocal() as s:
            r = await s.get(Recording, rec_id)
            if r:
                await run_analysis(r, s)
                _broadcast({"type": "new_recording", "id": rec_id, "filename": file.filename})

    background_tasks.add_task(_task)
    return {"id": rec_id, "filename": file.filename, "status": "queued"}


# ── Start stethoscope recording ───────────────────────────────────────────────
@app.post("/api/record")
async def start_recording(
    background_tasks: BackgroundTasks,
    port: str = Query("COM6"),
    baud: int = Query(250000),
    seconds: int = Query(10, ge=5, le=60),
    rate: int = Query(2000),
    normalize: bool = Query(True),
    volume_boost: float = Query(1.0),
):
    """
    Starts a blocking serial recording in a thread-pool worker.
    Progress is streamed via GET /api/record/status (SSE).
    When done, the WAV is auto-ingested by the folder watcher.
    """
    global _recording_state

    if _recording_state["active"]:
        raise HTTPException(409, "A recording is already in progress")

    _recording_state = {
        "active": True,
        "message": "Initialising…",
        "percent": 0,
        "error": None,
        "result": None,
    }

    def _progress_cb(msg: str, pct: int):
        _recording_state["message"] = msg
        _recording_state["percent"] = pct
        event = {"type": "record_progress", "message": msg, "percent": pct}
        for q in _record_listeners:
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass

    async def _run():
        global _recording_state
        try:
            result = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: record_and_save(
                    port=port, baud=baud, seconds=seconds, rate=rate,
                    normalize=normalize, volume_boost=volume_boost,
                    progress_cb=_progress_cb,
                ),
            )
            _recording_state["result"] = result["filename"]
            _recording_state["error"]  = None
            done_event = {"type": "record_done", "filename": result["filename"], "percent": 100}
        except Exception as exc:
            _recording_state["error"]  = str(exc)
            _recording_state["result"] = None
            done_event = {"type": "record_error", "error": str(exc), "percent": 0}
            log.error("[Record] Failed: %s", exc)
        finally:
            _recording_state["active"] = False

        # Push to both channels
        for q in _record_listeners:
            try:
                q.put_nowait(done_event)
            except asyncio.QueueFull:
                pass
        _broadcast(done_event)

    background_tasks.add_task(_run)
    return {"status": "recording", "port": port, "seconds": seconds}


# ── Recording progress SSE ────────────────────────────────────────────────────
@app.get("/api/record/status")
async def record_status_sse():
    """SSE stream that pushes recording progress events to the frontend."""
    q: asyncio.Queue = asyncio.Queue(maxsize=32)
    _record_listeners.append(q)

    async def generator() -> AsyncIterator[str]:
        try:
            # Immediately send current state
            yield f"data: {json.dumps({'type': 'record_state', **_recording_state})}\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(q.get(), timeout=30.0)
                    yield f"data: {json.dumps(event)}\n\n"
                    if event.get("type") in ("record_done", "record_error"):
                        break   # close stream when recording finishes
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        finally:
            if q in _record_listeners:
                _record_listeners.remove(q)

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ── Recording state (polling fallback) ────────────────────────────────────────
@app.get("/api/record/state")
async def record_state():
    """Simple JSON endpoint for polling the current recording state."""
    return _recording_state


# ── Waveform data ─────────────────────────────────────────────────────────────
@app.get("/api/recordings/{rec_id}/waveform")
async def get_waveform(
    rec_id: int,
    downsample: int = Query(4, ge=1, le=20),
    db: AsyncSession = Depends(get_db),
):
    """Returns downsampled waveform data for plotting."""
    import numpy as np
    from scipy.io.wavfile import read as wav_read

    rec = await db.get(Recording, rec_id)
    if not rec:
        raise HTTPException(404, "Recording not found")

    path = Path(rec.filepath)
    if not path.exists():
        raise HTTPException(404, "WAV file not found")

    fs, data = wav_read(str(path))
    if data.ndim > 1:
        data = data[:, 0]
    data = data.astype(np.float32)
    data = data / (np.max(np.abs(data)) + 1e-9)

    # Downsample
    if downsample > 1:
        data = data[::downsample]

    times = np.arange(len(data)) * downsample / fs

    return {
        "times":       times.tolist(),
        "amplitudes":  data.tolist(),
        "sample_rate": fs,
        "downsample":  downsample,
    }
