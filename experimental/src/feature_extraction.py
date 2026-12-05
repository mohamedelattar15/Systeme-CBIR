"""Export filename-aligned CBIR vectors with python -m src.feature_extraction."""

from pathlib import Path
from typing import BinaryIO

import cv2
import numpy as np

from . import shape_descriptors as shape
from . import skeleton_descriptors as skeleton
from .preprocessing import preprocess_image

SHAPE_NAMES = ("normalized_area", "normalized_perimeter", "circularity",
               *(f"hu_{index}" for index in range(1, 8)))
SKELETON_NAMES = ("total_length", "endpoint_count", "junction_count", "mean_branch_length")
EXAMPLES = ("apple-1.jpg", "bat-1.jpg", "bird-1.jpg", "car-01.jpg", "bell-10.jpg")
HU_SCALE = 1e-16


def extract_features(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return the raw 10 shape and 4 skeleton coordinates in declared order."""
    if mask.ndim != 2 or not np.isfinite(mask).all():
        raise ValueError("Expected a finite two-dimensional binary mask")
    if not np.any(mask):
        return np.zeros(len(SHAPE_NAMES)), np.zeros(len(SKELETON_NAMES))

    silhouette = np.array([
        shape.normalized_area(mask), shape.normalized_perimeter(mask),
        shape.circularity(mask), *shape.hu_moments(mask),
    ])
    graph = skeleton.build_graph(skeleton.skeletonize(mask))
    medial = np.array([
        skeleton.total_length(graph), skeleton.endpoint_count(graph),
        skeleton.junction_count(graph), skeleton.mean_branch_length(graph),
    ])
    if not (np.isfinite(silhouette).all() and np.isfinite(medial).all()):
        raise ValueError("Feature extraction produced a non-finite value")
    return silhouette, medial


def transform_hu(shape_vectors: np.ndarray) -> np.ndarray:
    """Compress the dynamic range of Hu invariants while retaining their signs."""
    transformed = shape_vectors.copy()
    hu = transformed[..., 3:]
    hu[:] = np.sign(hu) * np.log10(1 + np.abs(hu) / HU_SCALE)
    return transformed


def standardize(values: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return standardized coordinates and the mean and scale of each column."""
    center = values.mean(axis=0)
    spread = values.std(axis=0)
    scale = np.where(spread > 0, spread, 1.0)
    standardized = (values - center) / scale
    if not np.isfinite(standardized).all():
        raise ValueError("Standardization produced a non-finite value")
    return standardized, center, scale


def plot_examples(dataset: Path, destination: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, panels = plt.subplots(2, len(EXAMPLES), figsize=(13, 5), layout="constrained")
    for name, (contour_panel, skeleton_panel) in zip(EXAMPLES, panels.T):
        mask = preprocess_image(dataset / name).mask
        contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
        outline = cv2.cvtColor(mask // 4, cv2.COLOR_GRAY2RGB)
        cv2.drawContours(outline, contours, -1, (255, 174, 75), 1)
        medial = cv2.cvtColor(mask // 4, cv2.COLOR_GRAY2RGB)
        medial[skeleton.skeletonize(mask)] = (83, 224, 235)
        contour_panel.imshow(outline, interpolation="nearest")
        skeleton_panel.imshow(medial, interpolation="nearest")
        contour_panel.set_title(name)
        for panel in (contour_panel, skeleton_panel):
            panel.set_axis_off()
    fig.suptitle("Contours en haut, squelettes en bas")
    fig.savefig(destination, dpi=200)
    plt.close(fig)


def build_archive(paths, archive: Path | BinaryIO, *, on_image=None):
    """Extract and standardize the dataset, then write the requested index."""
    if not paths:
        raise ValueError("No JPEG images supplied")
    features_by_image = []
    for count, path in enumerate(paths, 1):
        features_by_image.append(extract_features(preprocess_image(path).mask))
        if on_image is not None:
            on_image(count)
    raw_shape, raw_skeleton = map(np.stack, zip(*features_by_image))
    shape_vectors, shape_mean, shape_scale = standardize(transform_hu(raw_shape))
    skeleton_vectors, skeleton_mean, skeleton_scale = standardize(raw_skeleton)

    np.savez_compressed(
        archive,
        filenames=np.array([path.name for path in paths]),
        shape_names=np.array(SHAPE_NAMES), skeleton_names=np.array(SKELETON_NAMES),
        A_raw=raw_shape, B_raw=raw_skeleton, A=shape_vectors, B=skeleton_vectors,
        C=np.concatenate((shape_vectors, skeleton_vectors), axis=1),
        shape_mean=shape_mean, shape_scale=shape_scale,
        skeleton_mean=skeleton_mean, skeleton_scale=skeleton_scale, hu_scale=HU_SCALE,
    )
    return raw_shape, raw_skeleton


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    dataset = root / "dataset" / "Formes"
    paths = sorted(dataset.glob("*.jpg"))
    if not paths:
        raise ValueError(f"No JPEG images found in {dataset}")
    features = root / "results" / "features"
    plots = root / "results" / "plots"
    features.mkdir(parents=True, exist_ok=True)
    plots.mkdir(parents=True, exist_ok=True)
    raw_shape, raw_skeleton = build_archive(paths, features / "descripteurs_formes.npz")
    plot_examples(dataset, plots / "contours_squelettes.png")
    print(f"{len(paths)} images: A={raw_shape.shape}, B={raw_skeleton.shape}, "
          f"C=({len(paths)}, {raw_shape.shape[1] + raw_skeleton.shape[1]})")
    indices = {path.name: index for index, path in enumerate(paths)}
    for name in EXAMPLES:
        index = indices[name]
        print(name, raw_shape[index], np.round(raw_skeleton[index], 3))


if __name__ == "__main__":
    main()
