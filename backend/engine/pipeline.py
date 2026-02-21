"""
engine/pipeline.py — Main Orchestrator
Ties together all processing modules into a single run_pipeline() call.

Pipeline:
  1. Extract frames from video (OpenCV)
  2. Normalize frames (CLAHE + bilateral)
  3. Extract edges (Canny + adaptive + morphology)
  4. Stabilize edges temporally (optical flow)
  5. Render styled frames
  6. Export to video
"""
import cv2
import json
import logging
from pathlib import Path

from engine.preprocess import normalize_frames
from engine.edges import extract_edges_batch
from engine.temporal import stabilize_edges
from engine.renderer import render_frames
from engine.export import export_video

logger = logging.getLogger(__name__)

_CONFIG_PATH = Path(__file__).parent.parent / "config" / "style_profiles.json"


def _load_profile(profile_name: str = "default") -> dict:
    with open(_CONFIG_PATH, "r") as f:
        profiles = json.load(f)
    profile = profiles.get(profile_name, profiles["default"])
    return profile


def _extract_frames(video_path: str) -> tuple[list, float]:
    """Read all frames from a video file. Returns (frames, fps)."""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    frames = []
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frames.append(frame)
    cap.release()

    if not frames:
        raise RuntimeError("Video file contained no readable frames.")

    logger.info(f"Extracted {len(frames)} frames at {fps:.1f} fps")
    return frames, fps


def run_pipeline(
    input_path: str,
    output_path: str,
    profile_name: str = "default",
    progress_callback=None
) -> str:
    """
    Full TSE processing pipeline.

    Args:
        input_path:  Path to input video file
        output_path: Destination path for processed video
        profile_name: Style profile key from style_profiles.json
        progress_callback: Optional callable(stage: str, pct: float)

    Returns:
        Absolute path to the output video.
    """
    def _emit(stage: str, pct: float):
        if progress_callback:
            progress_callback(stage, pct)
        logger.info(f"[{pct:.0f}%] {stage}")

    # --- Load style profile ---
    profile = _load_profile(profile_name)
    pre_cfg  = profile["preprocess"]
    edg_cfg  = profile["edges"]
    tmp_cfg  = profile["temporal"]
    rnd_cfg  = profile["renderer"]
    exp_cfg  = profile["export"]

    # 1. Extract frames
    _emit("Extracting frames", 0)
    raw_frames, source_fps = _extract_frames(input_path)

    # 2. Normalize
    _emit("Normalizing frames", 10)
    norm_frames = normalize_frames(raw_frames, pre_cfg)

    # 3. Edge detection
    _emit("Detecting edges", 30)
    edge_maps = extract_edges_batch(norm_frames, edg_cfg)

    # 4. Temporal stabilization
    _emit("Stabilizing motion", 55)
    stable_edges = stabilize_edges(edge_maps, norm_frames, tmp_cfg)

    # 5. Render
    _emit("Rendering style", 75)
    styled_frames = render_frames(stable_edges, rnd_cfg)

    # 6. Export
    _emit("Exporting video", 90)
    result = export_video(styled_frames, output_path, exp_cfg, source_fps)

    _emit("Done", 100)
    return result
