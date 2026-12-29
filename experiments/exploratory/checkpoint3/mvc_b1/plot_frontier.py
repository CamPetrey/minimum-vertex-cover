"""Plot wall-clock times from the required MVC exact-frontier result JSON."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import FuncFormatter


EXPERIMENTS = Path(__file__).resolve().parents[3]
FAMILIES = {
    "balanced_complete_bipartite": "Complete bipartite",
    "disjoint_stars": "Disjoint stars",
    "disjoint_triangles": "Disjoint triangles",
}
SOLVERS = {
    "exhaustive": ("Exhaustive", "#9A4A21"),
    "improved": ("Improved exact", "#20538A"),
}


def plot(rows, output):
    figure, axes = plt.subplots(1, len(FAMILIES), figsize=(10, 3.7), sharey=True)
    figure.subplots_adjust(left=0.09, right=0.98, bottom=0.24, top=0.76, wspace=0.18)
    has_timeout = False
    for axis, (family, title) in zip(axes, FAMILIES.items()):
        sizes = set()
        for algorithm, (label, color) in SOLVERS.items():
            trials = sorted(
                (row for row in rows if row["structure_value"] == family and row["algorithm"] == algorithm),
                key=lambda row: row["n"],
            )
            sizes.update(row["n"] for row in trials)
            finished = [row for row in trials if row["status"] == "OK" and row["valid"]]
            axis.plot([row["n"] for row in finished], [row["wall_time"] for row in finished],
                      label=label, color=color, marker="o", linewidth=1.8)
            timed_out = [row for row in trials if row["status"] == "TIMEOUT"]
            if timed_out:
                has_timeout = True
                axis.scatter([row["n"] for row in timed_out], [row["wall_time"] for row in timed_out],
                             color=color, marker="x", zorder=3)
        axis.set_title(title, loc="left", fontweight="semibold", fontsize=11)
        axis.set_xticks(sorted(sizes))
        axis.set_yscale("log")
        axis.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
        axis.grid(axis="y", alpha=0.24)
        axis.spines[["top", "right"]].set_visible(False)

    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.08, 0.89), ncols=2, frameon=False)
    axes[0].set_ylabel("Wall time (seconds, log scale)")
    figure.supxlabel("Vertices", y=0.12, fontsize=10)
    figure.suptitle("Minimum vertex cover exact-search frontier", x=0.09, ha="left", fontweight="bold")
    note = "Required course suite · Wall time includes runner overhead."
    if has_timeout:
        note += " × marks a timeout at its observed wall time."
    figure.text(0.09, 0.04, note, color="#475569", fontsize=9)
    figure.savefig(output, dpi=180)
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=EXPERIMENTS / "results/exact_frontier.json")
    parser.add_argument("--output", type=Path, default=EXPERIMENTS.parent / "presentation/figures/exact-frontier.png")
    args = parser.parse_args()
    result = json.loads(args.input.read_text(encoding="utf-8"))
    plot(result["rows"], args.output)


if __name__ == "__main__":
    main()
