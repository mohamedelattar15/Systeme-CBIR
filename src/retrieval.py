"""Search the silhouette index from the terminal or Python."""

import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from src.feature_extraction import HU_SCALE, extract_features, transform_hu
from src.preprocessing import preprocess_image

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "dataset" / "Formes"
ARCHIVE = ROOT / "results" / "features" / "descripteurs_formes.npz"
METRICS = ("euclidean", "manhattan")
REPRESENTATIONS = ("A", "B", "C")


def distances(query: np.ndarray, vectors: np.ndarray, metric: str) -> np.ndarray:
    difference = vectors - query
    if metric == "euclidean":
        return np.sqrt(np.sum(difference**2, axis=1))
    if metric == "manhattan":
        return np.sum(np.abs(difference), axis=1)
    raise ValueError(f"Unknown distance: {metric}")


@dataclass(frozen=True)
class Match:
    filename: str
    distance: float


class ImageIndex:
    """Filename-aligned, standardized shape and skeleton blocks."""

    def __init__(self, archive: Path = ARCHIVE, dataset: Path = DATASET):
        self.dataset = dataset.resolve()
        with np.load(archive) as data:
            self.filenames = tuple(data["filenames"].tolist())
            self.shape = data["A"]
            self.skeleton = data["B"]
            self.shape_mean, self.shape_scale = data["shape_mean"], data["shape_scale"]
            self.skeleton_mean, self.skeleton_scale = data["skeleton_mean"], data["skeleton_scale"]
            if data["hu_scale"] != HU_SCALE:
                raise ValueError("The index uses a different Hu transformation")
        self.rows = {name: row for row, name in enumerate(self.filenames)}
        if len(self.rows) != len(self.filenames):
            raise ValueError("Duplicate filenames in the index")
        for vectors, mean, scale in (
            (self.shape, self.shape_mean, self.shape_scale),
            (self.skeleton, self.skeleton_mean, self.skeleton_scale),
        ):
            if vectors.shape != (len(self.filenames), len(mean)) or mean.shape != scale.shape:
                raise ValueError("Inconsistent index dimensions")
            if not all(np.isfinite(array).all() for array in (vectors, mean, scale)) or (scale <= 0).any():
                raise ValueError("Invalid index values or scaling parameters")

    def query_vectors(self, query: str | Path) -> tuple[np.ndarray, np.ndarray, str | None]:
        path = Path(query)
        if path.parent == Path(".") and path.name in self.rows and not path.is_file():
            path = self.dataset / path.name
        path = path.resolve()
        # An external file can legitimately share a basename with a dataset file.
        if path.parent == self.dataset and path.name in self.rows:
            row = self.rows[path.name]
            return self.shape[row], self.skeleton[row], path.name
        shape, skeleton = extract_features(preprocess_image(path).mask)
        return ((transform_hu(shape) - self.shape_mean) / self.shape_scale,
                (skeleton - self.skeleton_mean) / self.skeleton_scale, None)

    def search(self, query: str | Path, representation: str = "C", metric: str = "euclidean",
               k: int = 5, alpha: float = .5) -> list[Match]:
        if representation not in REPRESENTATIONS or k < 1 or not 0 <= alpha <= 1:
            raise ValueError("Expected A/B/C, k >= 1 and 0 <= alpha <= 1")
        shape, skeleton, excluded = self.query_vectors(query)
        if representation == "A":
            scores = distances(shape, self.shape, metric)
        elif representation == "B":
            scores = distances(skeleton, self.skeleton, metric)
        else:
            exponent = .5 if metric == "euclidean" else 1
            shape_scores = distances(shape, self.shape, metric) / self.shape.shape[1]**exponent
            skeleton_scores = distances(skeleton, self.skeleton, metric) / self.skeleton.shape[1]**exponent
            scores = alpha * shape_scores + (1 - alpha) * skeleton_scores
        candidates = (Match(name, float(score)) for name, score in zip(self.filenames, scores)
                      if name != excluded)
        return sorted(candidates, key=lambda match: (match.distance, match.filename))[:k]


def main() -> None:
    parser = argparse.ArgumentParser(description="Recherche CBIR sur les silhouettes")
    parser.add_argument("query", help="Nom indexé ou chemin vers une image")
    parser.add_argument("--representation", choices=REPRESENTATIONS, default="C")
    parser.add_argument("--metric", choices=METRICS, default="euclidean")
    parser.add_argument("-k", type=int, default=5)
    parser.add_argument("--alpha", type=float, default=.5)
    args = parser.parse_args()
    try:
        index = ImageIndex()
        matches = index.search(args.query, args.representation, args.metric, args.k, args.alpha)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    path = Path(args.query)
    if path.parent == Path(".") and path.name in index.rows and not path.is_file():
        path = index.dataset / path.name
    print(f"Requête {path.resolve()} | vecteur {args.representation} | distance {args.metric}")
    if args.representation == "C":
        print(f"Poids du bloc A : {args.alpha:g}")
    for rank, match in enumerate(matches, 1):
        print(f"{rank:3d}  {match.filename:24s}  {match.distance:.8f}")


if __name__ == "__main__":
    main()
