"""
api/process.py — POST /process
Triggers the TSE pipeline in a background thread.
Exposes GET /status/{job_id} for polling.
"""
import asyncio
import threading
from pathlib import Path
from fastapi import APIRouter, HTTPException

from api.store import jobs
from engine.pipeline import run_pipeline

router = APIRouter()

OUTPUT_DIR = Path("outputs")
OUTPUT_DIR.mkdir(exist_ok=True)


def _run_in_thread(job_id: str, profile: str):
    """Executes the pipeline synchronously in a daemon thread."""
    job = jobs[job_id]
    input_path = job["input_path"]
    output_path = str(OUTPUT_DIR / f"{job_id}_output.mp4")

    def _progress(stage: str, pct: float):
        job["stage"] = stage
        job["progress"] = pct

    try:
        job["status"] = "processing"
        result = run_pipeline(
            input_path=input_path,
            output_path=output_path,
            profile_name=profile,
            progress_callback=_progress,
        )
        job["output_path"] = result
        job["status"] = "done"
        job["progress"] = 100
        job["stage"] = "Done"
    except Exception as e:
        job["status"] = "error"
        job["error"] = str(e)


@router.post("/process/{job_id}")
async def process_video(job_id: str, profile: str = "default"):
    """
    Start processing a previously uploaded video.
    Returns immediately — poll /status/{job_id} for updates.
    """
    if job_id not in jobs:
        raise HTTPException(404, "Job not found.")

    job = jobs[job_id]
    if job["status"] == "processing":
        raise HTTPException(409, "Job is already processing.")
    if job["status"] == "done":
        raise HTTPException(409, "Job already completed.")

    job["profile"] = profile

    thread = threading.Thread(
        target=_run_in_thread,
        args=(job_id, profile),
        daemon=True
    )
    thread.start()

    return {"job_id": job_id, "status": "processing"}


@router.get("/status/{job_id}")
async def get_status(job_id: str):
    """
    Poll processing status.
    Returns { job_id, status, stage, progress, error }
    """
    if job_id not in jobs:
        raise HTTPException(404, "Job not found.")

    job = jobs[job_id]
    return {
        "job_id": job_id,
        "status": job["status"],
        "stage": job["stage"],
        "progress": job["progress"],
        "error": job.get("error"),
    }
