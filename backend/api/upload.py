"""
api/upload.py — POST /upload
Accepts a video file, saves it to a temp location, returns a job_id.
"""
import uuid
import aiofiles
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException

from api.store import jobs

router = APIRouter()

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

ALLOWED_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
MAX_FILE_SIZE_MB = 500


@router.post("/upload")
async def upload_video(file: UploadFile = File(...)):
    """
    Upload a video file.
    Returns { job_id, filename, size_bytes }
    """
    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {suffix}. Allowed: {ALLOWED_EXTENSIONS}"
        )

    job_id = str(uuid.uuid4())
    dest = UPLOAD_DIR / f"{job_id}{suffix}"

    size = 0
    async with aiofiles.open(dest, "wb") as f:
        while chunk := await file.read(1024 * 1024):  # 1 MB chunks
            size += len(chunk)
            if size > MAX_FILE_SIZE_MB * 1024 * 1024:
                dest.unlink(missing_ok=True)
                raise HTTPException(413, "File exceeds 500 MB limit.")
            await f.write(chunk)

    jobs[job_id] = {
        "status": "uploaded",
        "input_path": str(dest),
        "output_path": None,
        "profile": "default",
        "progress": 0,
        "stage": "Uploaded",
        "error": None,
    }

    return {
        "job_id": job_id,
        "filename": file.filename,
        "size_bytes": size,
    }
