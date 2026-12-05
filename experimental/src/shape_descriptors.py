"""Shape descriptors for white-on-black binary masks."""

import cv2
import numpy as np


def normalized_area(mask: np.ndarray) -> float:
    """Fraction of the tight bounding box occupied by foreground."""
    rows, columns = np.nonzero(mask)
    if not rows.size:
        return 0.0
    box_area = (np.ptp(rows) + 1) * (np.ptp(columns) + 1)
    return float(rows.size / box_area)


def perimeter(mask: np.ndarray) -> int:
    """Count foreground pixel sides adjacent to background, including holes."""
    padded = np.pad(mask != 0, 1)
    horizontal = np.count_nonzero(padded[:, 1:] != padded[:, :-1])
    vertical = np.count_nonzero(padded[1:, :] != padded[:-1, :])
    return horizontal + vertical


def normalized_perimeter(mask: np.ndarray) -> float:
    """Divide the digital perimeter by the square root of foreground area."""
    area = np.count_nonzero(mask)
    return float(perimeter(mask) / np.sqrt(area)) if area else 0.0


def circularity(mask: np.ndarray) -> float:
    """Return four pi times foreground area divided by squared perimeter."""
    boundary = perimeter(mask)
    return float(4 * np.pi * np.count_nonzero(mask) / boundary**2) if boundary else 0.0


def hu_moments(mask: np.ndarray) -> np.ndarray:
    """Return the seven raw Hu invariants of the foreground distribution."""
    if not np.any(mask):
        return np.zeros(7)
    moments = cv2.moments((mask != 0).astype(np.uint8), binaryImage=True)
    return cv2.HuMoments(moments).ravel()
