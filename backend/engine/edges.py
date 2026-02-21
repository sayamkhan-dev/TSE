"""
Module B — Structure Extraction
Clean, minimal edges only. Noise aggressively filtered.
"""
import cv2
import numpy as np


def extract_edges(frame: np.ndarray, config: dict) -> np.ndarray:
    """
    Extract a clean, binary edge map from a single frame.
    Returns uint8 single-channel mask — white edges on black.
    """
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # ── Canny edges (primary, high-threshold to skip noise) ──
    canny = cv2.Canny(
        gray,
        threshold1=config.get("canny_low", 50),
        threshold2=config.get("canny_high", 130),
        apertureSize=3,
        L2gradient=True,
    )

    # ── Morphological closing fills gaps without adding noise ──
    ksize = config.get("morph_kernel_size", 3)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
    closed = cv2.morphologyEx(
        canny, cv2.MORPH_CLOSE, kernel,
        iterations=config.get("morph_iterations", 1),
    )

    # ── Remove tiny noise blobs via contour area filtering ──
    min_area = config.get("min_contour_area", 20)
    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    clean = np.zeros_like(closed)
    for cnt in contours:
        if cv2.contourArea(cnt) >= min_area:
            cv2.drawContours(clean, [cnt], -1, 255, thickness=cv2.FILLED)

    # Recover edge detail inside kept contours
    result = cv2.bitwise_and(closed, clean)

    # Final dilation: slightly thicken surviving edges for crisp render
    thin_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2))
    result = cv2.dilate(result, thin_k, iterations=1)

    return result


def extract_edges_batch(frames: list[np.ndarray], config: dict) -> list[np.ndarray]:
    return [extract_edges(f, config) for f in frames]
