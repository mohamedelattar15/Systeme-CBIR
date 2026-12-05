"""Audit the supplied silhouettes and generate exploratory figures."""

from collections import Counter
from pathlib import Path
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from scipy import ndimage as ndi


def main():
    root = Path(__file__).resolve().parents[1]
    dataset = root / "dataset" / "Formes"
    plots = root / "results" / "plots"
    plots.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    families = Counter()
    samples = {}
    measurements = []
    neighbors = np.ones((3, 3), dtype=int)
    for path in sorted(p for p in dataset.rglob("*") if p.is_file()):
        with Image.open(path) as image:
            counts["extension", path.suffix.lower()] += 1
            counts["format", image.format] += 1
            counts["mode", image.mode] += 1
            counts["size", image.size] += 1
            if image.mode == "RGB":
                rgb = np.asarray(image)
                counts["equal RGB channels"] += int(np.all(rgb == rgb[..., :1]))
            gray = np.asarray(image.convert("L"))
        levels = np.unique(gray)
        counts["strict 0/255"] += int(np.isin(levels, [0, 255]).all())
        counts["exactly two levels"] += int(len(levels) == 2)
        border = np.concatenate((gray[0], gray[-1], gray[:, 0], gray[:, -1]))
        white_background = np.median(border) >= 128
        counts["white background"] += int(white_background)
        mask = gray < 128 if white_background else gray >= 128
        labels, n = ndi.label(mask, structure=neighbors)
        sizes = np.bincount(labels.ravel())[1:]
        main_shape = labels == (sizes.argmax() + 1)
        holes = ndi.binary_fill_holes(main_shape) & ~main_shape
        ys, xs = np.nonzero(main_shape)
        height, width = gray.shape
        cov = np.cov(np.stack((xs, ys)))
        eigenvalues, axes = np.linalg.eigh(cov)
        axis = axes[:, -1]
        angle = np.degrees(np.arctan2(axis[1], axis[0])) % 180
        midtones = ~np.isin(gray, [0, 255])
        edge = ndi.binary_dilation(mask) ^ ndi.binary_erosion(mask)
        measurements.append([
            len(levels), midtones.mean(), mask.mean(), n,
            int(sizes.sum() - sizes.max()),
            ndi.label(holes)[1], xs.mean() / (width - 1), ys.mean() / (height - 1),
            angle, eigenvalues[0] / eigenvalues[-1],
            (midtones & edge).sum() / max(midtones.sum(), 1),
            (np.ptp(xs) + 1) / width,
            (np.ptp(ys) + 1) / height,
        ])
        counts["foreground touches border"] += int(
            mask[0].any() or mask[-1].any() or mask[:, 0].any() or mask[:, -1].any()
        )
        if n > 1:
            print("components", path.name, sorted(sizes.tolist(), reverse=True))
        family = re.sub(r"-\d+$", "", path.stem)
        families[family] += 1
        number = int(path.stem.rsplit("-", 1)[-1])
        if family not in samples or number < samples[family][0]:
            samples[family] = (number, path.stem, gray, mask)

    print("subdirectories", [str(p.relative_to(dataset)) for p in dataset.rglob("*") if p.is_dir()])
    print(counts)
    print(families)
    data = np.asarray(measurements)
    names = ["levels", "midtones", "foreground", "components", "secondary pixels",
             "holes", "center x", "center y", "angle", "axis ratio", "edge midtones",
             "box width", "box height"]
    for name, values in zip(names, data.T):
        print(name, "min/median/max", np.round(np.quantile(values, [0, .5, 1]), 5),
              "mean", round(values.mean(), 5), "nonzero", np.count_nonzero(values))
        if name in {"components", "holes"}:
            print(Counter(values.astype(int)))
    print("center deviation > 10% on either axis", np.count_nonzero(
        np.max(np.abs(data[:, 6:8] - .5), axis=1) > .1))
    print("angles for elongated shapes (minor/major variance <= 0.5)",
          np.histogram(data[data[:, 9] <= .5, 8], bins=np.arange(0, 181, 30))[0])

    fig, panels = plt.subplots(2, len(samples), figsize=(15, 4), layout="constrained")
    for (_, (_, stem, gray, mask)), (original, binary) in zip(sorted(samples.items()), panels.T):
        original.imshow(gray, cmap="gray", vmin=0, vmax=255)
        original.set_title(stem)
        binary.imshow(~mask, cmap="gray", vmin=0, vmax=1)
        original.set_axis_off()
        binary.set_axis_off()
    fig.suptitle("JPEG décodés en haut, masques au seuil 128 en bas")
    fig.savefig(plots / "formes_mosaique.png", dpi=160)
    plt.close(fig)

    fig, panels = plt.subplots(1, 3, figsize=(12, 3.7), layout="constrained")
    panels[0].hist(data[:, 2] * 100, bins=15)
    panels[0].set_xlabel("Premier plan (%)")
    panels[1].hist(data[:, 1] * 100, bins=15)
    panels[1].set_xlabel("Pixels de niveaux 1 à 254 (%)")
    for panel in panels[:2]:
        panel.set_ylabel("Nombre d’images")
    panels[2].scatter(data[:, 6], data[:, 7], alpha=.5)
    panels[2].axhline(.5, color="gray")
    panels[2].axvline(.5, color="gray")
    panels[2].set(xlim=(0, 1), ylim=(1, 0), aspect="equal",
                  xlabel="Centre horizontal", ylabel="Centre vertical")
    fig.savefig(plots / "formes_distributions.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()
