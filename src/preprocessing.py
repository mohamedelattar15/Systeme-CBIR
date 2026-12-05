"""Prepare white-on-black silhouette masks without modifying their geometry."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage


@dataclass(frozen=True)
class PreprocessingResult:
    grayscale: np.ndarray
    binary: np.ndarray
    mask: np.ndarray
    # Half-open coordinates (left, top, right, bottom) in the source image.
    bounds: tuple[int, int, int, int]
    component_areas: tuple[int, ...]
    background_is_light: bool


def preprocess_image(path: str | Path, *, margin: int = 8) -> PreprocessingResult:
    """Threshold a silhouette at 128 and crop all foreground with black padding.

    The majority class on the outer frame is taken as background. Ties fall
    back to the majority over the whole image, then to a dark background.
    All components, including isolated pixels, contribute to the crop.
    """
    if not isinstance(margin, int) or margin < 1:
        raise ValueError("margin must be a positive integer")

    with Image.open(path) as image:
        grayscale = np.asarray(image.convert("L"))
    light = grayscale >= 128
    frame = np.ones(light.shape, dtype=bool)
    frame[1:-1, 1:-1] = False
    light_on_frame = np.count_nonzero(light[frame])
    frame_balance = 2 * light_on_frame - np.count_nonzero(frame)
    if frame_balance == 0:
        frame_balance = 2 * np.count_nonzero(light) - light.size
    background_is_light = frame_balance > 0
    foreground = ~light if background_is_light else light
    rows, columns = np.nonzero(foreground)
    if rows.size == 0:
        raise ValueError(f"No silhouette after thresholding: {path}")

    labels, _ = ndimage.label(foreground, structure=np.ones((3, 3), dtype=bool))
    areas = tuple(sorted(np.bincount(labels.ravel())[1:].tolist(), reverse=True))
    left, top = int(columns.min()), int(rows.min())
    right, bottom = int(columns.max()) + 1, int(rows.max()) + 1
    binary = foreground.astype(np.uint8) * 255
    mask = np.pad(binary[top:bottom, left:right], margin, constant_values=0)
    return PreprocessingResult(
        grayscale, binary, mask, (left, top, right, bottom), areas, background_is_light
    )
