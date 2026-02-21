"""
Module A — Frame Normalization
Removes lighting inconsistency and suppresses noise aggressively
before edge detection.
"""
import cv2
import numpy as np


def normalize_frame(frame: np.ndarray, config: dict) -> np.ndarray:
    """
    CLAHE histogram equalization (L channel only) + strong bilateral filter.
    The bilateral filter is deliberately strong here — it will be applied
    before edge detection, so we WANT to smooth textures (grass, crowd)
    while keeping structural edges (players, lines).
    """
    # CLAHE on L channel only (preserves hue/saturation)
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    clahe = cv2.createCLAHE(
        clipLimit=config.get("clahe_clip_limit", 2.5),
        tileGridSize=tuple(config.get("clahe_tile_grid", [8, 8])),
    )
    l_eq = clahe.apply(l_ch)
    equalized = cv2.cvtColor(cv2.merge([l_eq, a_ch, b_ch]), cv2.COLOR_LAB2BGR)

    # Bilateral filter: preserves edges, destroys fine texture noise
    smoothed = cv2.bilateralFilter(
        equalized,
        d=config.get("bilateral_d", 9),
        sigmaColor=config.get("bilateral_sigma_color", 80),
        sigmaSpace=config.get("bilateral_sigma_space", 80),
    )

    # Second pass: gentle Gaussian to kill any remaining high-freq noise
    # before Canny (Canny is sensitive to texture)
    result = cv2.GaussianBlur(smoothed, (3, 3), 0)
    return result


def normalize_frames(frames: list[np.ndarray], config: dict) -> list[np.ndarray]:
    return [normalize_frame(f, config) for f in frames]
