"""Exhaustive prefix-based retrieval evaluation on the fixed Formes index."""

from collections import Counter, defaultdict
import csv
import gzip
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from .feature_analysis import category
from .feature_extraction import EXAMPLES
from .retrieval import ARCHIVE, METRICS, REPRESENTATIONS, ROOT, ImageIndex

KS = (5, 10, 15)
ALPHA = .5
METRIC_FIELDS = ("precision", "recall", "f1", "ap_full")


def query_metrics(relevance, total_relevant: int, k: int) -> tuple[float, float, float, float]:
    """Compute P/R/F1 at k and AP over the full ranked candidate list."""
    if total_relevant <= 0 or k < 1 or k > len(relevance):
        raise ValueError("Metrics require relevant neighbors and a valid cutoff")
    relevant = np.asarray(relevance, dtype=bool)
    cumulative = np.cumsum(relevant)
    if cumulative[-1] != total_relevant:
        raise ValueError("AP requires a complete ranking of the relevant neighbors")
    hits = int(cumulative[k - 1])
    precision, recall = hits / k, hits / total_relevant
    f1 = 2 * hits / (k + total_relevant)
    relevant_ranks = np.flatnonzero(relevant) + 1
    ap = float(np.mean(cumulative[relevant_ranks - 1] / relevant_ranks))
    return precision, recall, f1, ap


def save_csv(path: Path, header, rows) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)


def plot_examples(index, ranked_examples, output):
    for query, rankings in ranked_examples.items():
        fig, axes = plt.subplots(len(rankings), 6, squeeze=False,
                                 figsize=(13, max(3, len(rankings) * 10 / 6)), layout="constrained")
        for row, ((metric, representation), matches) in enumerate(rankings.items()):
            for column, filename in enumerate([query, *(match.filename for match in matches)]):
                axis = axes[row, column]
                with Image.open(index.dataset / filename) as image:
                    axis.imshow(image.convert("L"), cmap="gray", vmin=0, vmax=255)
                axis.set_xticks([])
                axis.set_yticks([])
                if column == 0:
                    axis.set_ylabel(f"{representation} · {metric}")
                    axis.set_title("Requête")
                else:
                    match = matches[column - 1]
                    color = "darkgreen" if category(filename) == category(query) else "black"
                    axis.set_title(f"{column}. {filename}\n{match.distance:.3f}", fontsize=9, color=color)
        fig.suptitle(f"{query} · Les cinq premiers résultats par représentation et distance")
        fig.savefig(output / f"recherche_{Path(query).stem}.png", dpi=140)
        plt.close(fig)


def plot_comparison(summary, destination, ks=KS):
    fig, axes = plt.subplots(2, 2, figsize=(10, 7), layout="constrained")
    for axis, label, column in zip(axes.flat, ("Precision@K", "Recall@K", "F1@K", "mAP"), range(4, 8)):
        for metric in METRICS:
            for representation in REPRESENTATIONS:
                rows = [row for row in summary if row[:2] == (metric, representation)]
                if not rows:
                    continue
                if column == 7:
                    rows = rows[:1]
                    axis.scatter([f"{representation}\n{metric}"], [rows[0][column]])
                else:
                    axis.plot(ks, [row[column] for row in rows], marker="o",
                              label=f"{representation} · {metric}")
        axis.set(title=label, ylim=(0, 1))
        if column != 7:
            axis.set_xticks(ks, labels=ks)
    axes.flat[0].legend(fontsize=8)
    fig.savefig(destination, dpi=150)
    plt.close(fig)


def evaluate(index, output: Path, *, ks=KS, metrics=METRICS, representations=REPRESENTATIONS,
             alpha=ALPHA, on_query=None, on_artifacts=None, index_name=None):
    ks = tuple(sorted(ks))
    output.mkdir(parents=True, exist_ok=True)
    labels = {name: category(name) for name in index.filenames}
    counts = Counter(labels.values())
    runs = defaultdict(list)
    runs_by_category = defaultdict(list)
    per_query = []
    examples = {}
    with gzip.open(output / "classements.csv.gz", "wt", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(("query", "metric", "representation", "rank", "filename", "distance", "relevant"))
        for count, query in enumerate(index.filenames, 1):
            label = labels[query]
            relevant_count = counts[label] - 1
            for metric in metrics:
                for representation in representations:
                    matches = index.search(index.dataset / query, representation, metric,
                                           len(index.filenames) - 1, alpha)
                    relevance = [labels[match.filename] == label for match in matches]
                    writer.writerows(
                        (query, metric, representation, rank, match.filename, match.distance, int(relevant))
                        for rank, (match, relevant) in enumerate(zip(matches, relevance), 1)
                    )
                    if query in EXAMPLES:
                        examples.setdefault(query, {})[(metric, representation)] = matches[:5]
                    for k in ks:
                        prefix = (query, label, metric, representation, k, relevant_count)
                        if not relevant_count:
                            per_query.append((*prefix, "singleton", "", "", "", ""))
                            continue
                        values = query_metrics(relevance, relevant_count, k)
                        per_query.append((*prefix, "included", *values))
                        runs[(metric, representation, k)].append(values)
                        runs_by_category[(label, metric, representation, k)].append(values)

            if on_query is not None:
                on_query(count)

    if on_artifacts is not None:
        on_artifacts()
    summary = [(*key, len(values), *np.mean(values, axis=0)) for key, values in sorted(runs.items())]
    group_summary = [(*key, len(values), *np.mean(values, axis=0))
                     for key, values in sorted(runs_by_category.items())]
    aggregate_fields = ("metric", "representation", "k", "queries", "precision", "recall", "f1", "map_full")
    save_csv(output / "comparaison.csv", aggregate_fields, summary)
    save_csv(output / "comparaison_par_categorie.csv", ("category", *aggregate_fields), group_summary)
    save_csv(output / "metriques_par_requete.csv",
             ("query", "category", "metric", "representation", "k", "relevant_count", "status",
              *METRIC_FIELDS), per_query)
    parameters = {
        "index": index_name or ARCHIVE.relative_to(ROOT).as_posix(), "categories": dict(counts),
        "k": ks, "qualitative_k": 5, "metrics": metrics, "representations": representations,
        "alpha": alpha, "fusion": "alpha * dA / pA**s + (1-alpha) * dB / pB**s",
        "dimension_exponent": {"euclidean": .5, "manhattan": 1},
        "normalization": "fixed archive statistics fitted on all indexed images; signed log Hu before z-score",
        "relevance": "same filename prefix, excluding the query",
        "singleton": "retained among candidates and in qualitative rankings, omitted from metric averages",
        "excluded_queries": [name for name in index.filenames if counts[labels[name]] == 1],
        "tie_break": "filename ascending",
        "averaging": "arithmetic mean over eligible queries; AP computed over the full ranking",
    }
    (output / "parametres.json").write_text(json.dumps(parameters, indent=2) + "\n", encoding="utf-8")
    plot_examples(index, examples, output)
    plot_comparison(summary, output / "comparaison.png", ks)
    return summary, group_summary, examples


def main() -> None:
    summary, _, _ = evaluate(ImageIndex(), ROOT / "results" / "evaluation")
    for metric, representation, k, count, precision, recall, f1, mean_ap in summary:
        print(f"{metric:10s} {representation} K={k:2d} n={count} "
              f"P={precision:.4f} R={recall:.4f} F1={f1:.4f} mAP={mean_ap:.4f}")


if __name__ == "__main__":
    main()
