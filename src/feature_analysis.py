"""Audit the indexed features and produce a contact sheet for label review."""

from collections import Counter
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from src.feature_extraction import HU_SCALE, transform_hu

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "dataset" / "Formes"
ARCHIVE = ROOT / "results" / "features" / "descripteurs_formes.npz"


def category(filename: str) -> str:
    return Path(filename).stem.rsplit("-", 1)[0]


def main() -> None:
    output = ROOT / "results" / "evaluation"
    output.mkdir(parents=True, exist_ok=True)
    with np.load(ARCHIVE) as archive:
        filenames = archive["filenames"].tolist()
        assert filenames == sorted(path.name for path in DATASET.glob("*.jpg"))
        assert archive["hu_scale"] == HU_SCALE
        for block, values, prefix in (
            ("A", transform_hu(archive["A_raw"]), "shape"),
            ("B", archive["B_raw"], "skeleton"),
        ):
            mean = values.mean(axis=0)
            scale = np.where(values.std(axis=0) == 0, 1, values.std(axis=0))
            np.testing.assert_allclose(archive[f"{prefix}_mean"], mean)
            np.testing.assert_allclose(archive[f"{prefix}_scale"], scale)
            np.testing.assert_allclose(archive[block], (values - mean) / scale)
        np.testing.assert_array_equal(archive["C"], np.column_stack((archive["A"], archive["B"])))
        names = np.r_[archive["shape_names"], archive["skeleton_names"]]
        raw = np.column_stack((archive["A_raw"], archive["B_raw"]))
        standardized = archive["C"]
    counts = Counter(map(category, filenames))
    print("Categories:", dict(counts))
    with (output / "distribution_features.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(("feature", "min", "q25", "median", "q75", "max", "mean", "std", "unique"))
        for name, values in zip(names, raw.T):
            writer.writerow((name, *np.quantile(values, [0, .25, .5, .75, 1]),
                             values.mean(), values.std(), len(np.unique(values))))
    varying = standardized.std(axis=0) > 0
    correlation = np.full((len(names), len(names)), np.nan)
    correlation[np.ix_(varying, varying)] = np.corrcoef(standardized[:, varying], rowvar=False)
    with (output / "correlations_pearson.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(("feature", *names))
        writer.writerows((name, *row) for name, row in zip(names, correlation))
    print("Constant:", names[~varying].tolist())
    for row, column in zip(*np.nonzero(np.triu(np.abs(correlation) >= .8, 1))):
        print(names[row], names[column], f"{correlation[row, column]:+.4f}")
    error = np.max(np.abs(raw[:, 2] - 4 * np.pi / raw[:, 1]**2))
    print(f"Perimeter/circularity Pearson {correlation[1, 2]:+.4f}; formula error {error:.3g}")

    fig, axes = plt.subplots(4, 4, figsize=(12, 8), layout="constrained")
    for name, values, axis in zip(names, standardized.T, axes.flat):
        axis.hist(values, bins=18)
        axis.set_title(name)
    axes.flat[-2].scatter(raw[:, 1], raw[:, 2], s=8)
    axes.flat[-2].set(xlabel="Périmètre normalisé", ylabel="Circularité")
    axes.flat[-1].set_axis_off()
    fig.savefig(output / "distributions_features.png", dpi=135)
    plt.close(fig)

    # Keep each prefix on its own row for a complete visual audit.
    sheet = Image.new("RGB", (1600, 64 * len(counts)), "white")
    from PIL import ImageDraw
    draw = ImageDraw.Draw(sheet)
    for row, label in enumerate(counts):
        draw.text((4, row * 64 + 24), label, fill="black")
        names_in_group = [name for name in filenames if category(name) == label]
        for column, filename in enumerate(names_in_group):
            with Image.open(DATASET / filename) as image:
                image.thumbnail((72, 48))
                x = 80 + column * 76
                sheet.paste(image, (x, row * 64))
                draw.text((x, row * 64 + 49), Path(filename).stem.rsplit("-", 1)[1], fill="black")
    sheet.save(output / "audit_prefixes.png")


if __name__ == "__main__":
    main()
