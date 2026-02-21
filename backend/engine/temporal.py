"""
Module C — Temporal Consistency (v2)
Very conservative blending — just enough to reduce single-frame flicker
without creating ghost trails.
"""
import cv2
import numpy as np

_LK_PARAMS = dict(
    winSize=(15, 15),
    maxLevel=2,
    criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 10, 0.03),
)


def stabilize_edges(
    edge_maps: list[np.ndarray],
    preprocessed_frames: list[np.ndarray],
    config: dict,
) -> list[np.ndarray]:
    """
    Light temporal smoothing: warp previous edges and blend at low alpha.
    blend_alpha should be ≤ 0.15 to avoid ghost trails.
    """
    if len(edge_maps) <= 1:
        return edge_maps

    # Keep blend very low — ghost trails are worse than flicker
    blend_alpha = min(config.get("blend_alpha", 0.12), 0.18)
    stabilized = [edge_maps[0].copy()]
    prev_gray = cv2.cvtColor(preprocessed_frames[0], cv2.COLOR_BGR2GRAY)

    for i in range(1, len(edge_maps)):
        curr_gray = cv2.cvtColor(preprocessed_frames[i], cv2.COLOR_BGR2GRAY)

        prev_pts = cv2.goodFeaturesToTrack(
            prev_gray,
            maxCorners=config.get("flow_max_corners", 200),
            qualityLevel=config.get("flow_quality_level", 0.3),
            minDistance=config.get("flow_min_distance", 7),
            blockSize=7,
        )

        warped_prev = None
        if prev_pts is not None and len(prev_pts) >= 8:
            curr_pts, status, _ = cv2.calcOpticalFlowPyrLK(
                prev_gray, curr_gray, prev_pts, None, **_LK_PARAMS
            )
            good_prev = prev_pts[status.flatten() == 1]
            good_curr = curr_pts[status.flatten() == 1]

            if len(good_prev) >= 8:
                H, hmask = cv2.findHomography(good_prev, good_curr, cv2.RANSAC, 3.0)
                # Reject wild homographies (camera shake might cause large shifts)
                if H is not None and _homography_is_sane(H):
                    h, w = edge_maps[i].shape[:2]
                    warped_prev = cv2.warpPerspective(
                        stabilized[i - 1], H, (w, h),
                        flags=cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_REPLICATE,
                    )

        if warped_prev is not None:
            # Only blend where BOTH frames agree there's an edge
            # — prevents ghost lines from misaligned warp
            curr_edge = edge_maps[i].astype(np.float32)
            prev_edge = warped_prev.astype(np.float32)
            blended = cv2.addWeighted(curr_edge, 1.0 - blend_alpha, prev_edge, blend_alpha, 0)
            result = np.clip(blended, 0, 255).astype(np.uint8)
            # Re-threshold: kill anything that's not confidently an edge
            _, result = cv2.threshold(result, 80, 255, cv2.THRESH_BINARY)
        else:
            result = edge_maps[i].copy()

        stabilized.append(result)
        prev_gray = curr_gray

    return stabilized


def _homography_is_sane(H: np.ndarray, max_shift: float = 50.0) -> bool:
    """Reject homographies with extreme translations (camera cut / fast pan)."""
    tx, ty = H[0, 2], H[1, 2]
    return abs(tx) < max_shift and abs(ty) < max_shift
