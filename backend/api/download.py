"""
api/download.py
GET /download/{job_id}  → file download (attachment)
GET /stream/{job_id}    → inline video streaming for <video> tag
"""
from pathlib import Path
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse

from api.store import jobs

router = APIRouter()


def _get_output_path(job_id: str) -> Path:
    if job_id not in jobs:
        raise HTTPException(404, "Job not found.")
    job = jobs[job_id]
    if job["status"] != "done":
        raise HTTPException(400, f"Job not ready. Status: {job['status']}")
    path = job.get("output_path")
    if not path or not Path(path).exists():
        raise HTTPException(500, "Output file not found on server.")
    return Path(path)


@router.get("/download/{job_id}")
async def download_video(job_id: str):
    """Download processed video as file attachment."""
    path = _get_output_path(job_id)
    return FileResponse(
        path=str(path),
        media_type="video/mp4",
        filename=f"tse_{job_id}.mp4",
        headers={"Content-Disposition": f'attachment; filename="tse_{job_id}.mp4"'},
    )


@router.get("/stream/{job_id}")
async def stream_video(job_id: str, request: Request):
    """
    Stream video inline for browser <video> element.
    Supports HTTP Range requests (required for seek/scrub).
    """
    path = _get_output_path(job_id)
    file_size = path.stat().st_size

    range_header = request.headers.get("range")

    if range_header:
        # Parse Range: bytes=start-end
        range_val = range_header.strip().replace("bytes=", "")
        parts = range_val.split("-")
        start = int(parts[0]) if parts[0] else 0
        end = int(parts[1]) if parts[1] else file_size - 1
        end = min(end, file_size - 1)
        chunk_size = end - start + 1

        def _iter_range():
            with open(path, "rb") as f:
                f.seek(start)
                remaining = chunk_size
                while remaining > 0:
                    read_size = min(65536, remaining)
                    data = f.read(read_size)
                    if not data:
                        break
                    remaining -= len(data)
                    yield data

        return StreamingResponse(
            _iter_range(),
            status_code=206,
            media_type="video/mp4",
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(chunk_size),
                "Content-Disposition": "inline",
            },
        )

    # No Range header — serve full file
    def _iter_full():
        with open(path, "rb") as f:
            while chunk := f.read(65536):
                yield chunk

    return StreamingResponse(
        _iter_full(),
        media_type="video/mp4",
        headers={
            "Content-Length": str(file_size),
            "Accept-Ranges": "bytes",
            "Content-Disposition": "inline",
        },
    )
