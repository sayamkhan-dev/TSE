"""
Module D — Style Renderer
Produces a clean, binary tactical sketch:
  • Pure white background
  • Crisp dark lines (no gray bleed)
  • Controlled anti-aliasing
"""
import cv2
import numpy as np


def render_frame(edge_map: np.ndarray, config: dict) -> np.ndarray:
    """
    Convert an edge mask into the final styled frame.
    Edge map is thresholded to binary first — no gray gradients.
    """
    bg_value   = config.get("background_lightness", 255)   # pure white
    line_color = tuple(config.get("line_color", [18, 18, 22]))  # near-black
    dil_ksize  = config.get("edge_dilation_kernel", 1)
    aa_sigma   = config.get("antialias_sigma", 0.6)
    edge_threshold = config.get("edge_threshold", 60)

    h, w = edge_map.shape[:2]

    # ── Step 1: Hard threshold → binary edge mask ──
    _, binary = cv2.threshold(edge_map, edge_threshold, 255, cv2.THRESH_BINARY)

    # ── Step 2: Controlled dilation for line weight ──
    if dil_ksize > 0:
        kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, (dil_ksize + 1, dil_ksize + 1)
        )
        binary = cv2.dilate(binary, kernel, iterations=1)

    # ── Step 3: Subtle anti-aliasing (only on the edges, not the field) ──
    if aa_sigma > 0:
        softened = cv2.GaussianBlur(binary.astype(np.float32), (0, 0), aa_sigma)
    else:
        softened = binary.astype(np.float32)

    # Normalize to 0–1 alpha map
    alpha = softened / 255.0

    # ── Step 4: Composite: alpha=1 → line_color, alpha=0 → background ──
    canvas = np.full((h, w, 3), bg_value, dtype=np.float32)
    line_arr = np.array(line_color, dtype=np.float32)

    for c in range(3):
        canvas[:, :, c] = bg_value * (1.0 - alpha) + line_arr[c] * alpha

    return np.clip(canvas, 0, 255).astype(np.uint8)


def render_frames(edge_maps: list[np.ndarray], config: dict) -> list[np.ndarray]:
    return [render_frame(e, config) for e in edge_maps]
