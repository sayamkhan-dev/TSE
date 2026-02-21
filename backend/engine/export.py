"""
Module E — Video Export
Primary: FFmpeg → H.264 MP4 (browser-compatible, streamable)
Fallback: OpenCV VideoWriter with avc1/mp4v
"""
import cv2
import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

PRESETS = {
    "original": None,
    "tiktok":   (1080, 1920),
    "youtube":  (1920, 1080),
    "square":   (1080, 1080),
}


def export_video(
    frames: list[np.ndarray],
    output_path: str,
    config: dict,
    source_fps: float = 30.0,
) -> str:
    if not frames:
        raise ValueError("No frames to export.")

    fps = float(config.get("fps", source_fps))
    preset_name = config.get("preset", "original")
    preset_res = PRESETS.get(preset_name)

    if preset_res:
        out_w, out_h = preset_res
    else:
        out_h, out_w = frames[0].shape[:2]

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    # Ensure even dimensions (required by H.264)
    out_w = out_w if out_w % 2 == 0 else out_w - 1
    out_h = out_h if out_h % 2 == 0 else out_h - 1

    # Resize / fit frames to target resolution
    final_frames = [
        _fit_frame(f, out_w, out_h, config) if preset_res else _ensure_even(f)
        for f in frames
    ]

    # ── Try FFmpeg first (browser-compatible H.264) ──
    if _ffmpeg_export(final_frames, output_path, fps, out_w, out_h):
        logger.info(f"Exported via FFmpeg → {output_path}")
        return str(Path(output_path).resolve())

    # ── Fallback: OpenCV VideoWriter ──
    logger.warning("FFmpeg unavailable; falling back to OpenCV VideoWriter.")
    _opencv_export(final_frames, output_path, fps, out_w, out_h)
    return str(Path(output_path).resolve())


# ─────────────────────────────────────────────────────
# FFmpeg export (writes PNG frames → H.264 MP4)
# ─────────────────────────────────────────────────────

def _ffmpeg_export(
    frames: list[np.ndarray],
    output_path: str,
    fps: float,
    out_w: int,
    out_h: int,
) -> bool:
    """Write frames to temp PNGs, encode via FFmpeg H.264. Returns True on success."""
    tmpdir = tempfile.mkdtemp(prefix="tse_frames_")
    try:
        for i, frame in enumerate(frames):
            cv2.imwrite(os.path.join(tmpdir, f"{i:06d}.png"), frame)

        cmd = [
            "ffmpeg", "-y",
            "-framerate", str(fps),
            "-i", os.path.join(tmpdir, "%06d.png"),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",       # universal browser compatibility
            "-crf", "18",                 # near-lossless quality
            "-preset", "fast",
            "-movflags", "+faststart",    # web streaming: moov atom at front
            "-vf", f"scale={out_w}:{out_h}",
            output_path,
        ]
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=600,
        )
        if result.returncode != 0:
            logger.warning(f"FFmpeg stderr: {result.stderr[-500:]}")
        return result.returncode == 0

    except (FileNotFoundError, subprocess.TimeoutExpired, Exception) as e:
        logger.warning(f"FFmpeg export failed: {e}")
        return False
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


# ─────────────────────────────────────────────────────
# OpenCV fallback
# ─────────────────────────────────────────────────────

def _opencv_export(
    frames: list[np.ndarray],
    output_path: str,
    fps: float,
    out_w: int,
    out_h: int,
) -> None:
    for fourcc_str in ("avc1", "mp4v"):
        fourcc = cv2.VideoWriter_fourcc(*fourcc_str)
        writer = cv2.VideoWriter(output_path, fourcc, fps, (out_w, out_h))
        if writer.isOpened():
            for frame in frames:
                writer.write(frame)
            writer.release()
            logger.info(f"Exported via OpenCV ({fourcc_str}) → {output_path}")
            return
    raise RuntimeError("OpenCV VideoWriter: no working codec found (avc1, mp4v).")


# ─────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────

def _ensure_even(frame: np.ndarray) -> np.ndarray:
    h, w = frame.shape[:2]
    w2 = w if w % 2 == 0 else w - 1
    h2 = h if h % 2 == 0 else h - 1
    return frame[:h2, :w2]


def _fit_frame(
    frame: np.ndarray,
    out_w: int,
    out_h: int,
    config: dict,
) -> np.ndarray:
    bg = config.get("background_lightness", 252)
    fh, fw = frame.shape[:2]
    scale = min(out_w / fw, out_h / fh)
    new_w = int(fw * scale) & ~1   # keep even
    new_h = int(fh * scale) & ~1
    resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_LANCZOS4)
    canvas = np.full((out_h, out_w, 3), bg, dtype=np.uint8)
    x_off = (out_w - new_w) // 2
    y_off = (out_h - new_h) // 2
    canvas[y_off:y_off + new_h, x_off:x_off + new_w] = resized
    return canvas
