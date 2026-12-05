"""Generate inspection sheets using python -m tests.visualize_preprocessing."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.preprocessing import preprocess_image


def save_sheet(entries, destination, columns):
    groups = (len(entries) + columns - 1) // columns
    fig, axes = plt.subplots(groups * 2, columns, squeeze=False,
                             figsize=(columns * 2.3, groups * 4.2), layout="constrained")
    for axis in axes.flat:
        axis.set_axis_off()
    for index, (name, result) in enumerate(entries):
        group, column = divmod(index, columns)
        original, processed = axes[group * 2:group * 2 + 2, column]
        original.imshow(result.grayscale, cmap="gray", vmin=0, vmax=255, interpolation="nearest")
        original.set_title(name)
        processed.imshow(result.mask, cmap="gray", vmin=0, vmax=255, interpolation="nearest")
    fig.suptitle("JPEG en niveaux de gris en haut, masque recadré en bas")
    fig.savefig(destination, dpi=135)
    plt.close(fig)


def main():
    root = Path(__file__).resolve().parents[1]
    plots = root / "results" / "plots"
    plots.mkdir(parents=True, exist_ok=True)
    examples = []
    contacts = []
    prefixes = set()
    for path in sorted((root / "dataset" / "Formes").glob("*.jpg")):
        result = preprocess_image(path)
        entry = path.name, result
        prefix = path.stem.rsplit("-", 1)[0]
        if prefix not in prefixes or len(result.component_areas) > 1 or path.name == "bell-10.jpg":
            examples.append(entry)
            prefixes.add(prefix)
        left, top, right, bottom = result.bounds
        height, width = result.binary.shape
        if left == 0 or top == 0 or right == width or bottom == height:
            contacts.append(entry)
    save_sheet(examples, plots / "pretraitement_avant_apres.png", columns=5)
    for start in range(0, len(contacts), 12):
        save_sheet(contacts[start:start + 12],
                   plots / f"pretraitement_bords_{start // 12 + 1}.png", columns=6)


if __name__ == "__main__":
    main()
