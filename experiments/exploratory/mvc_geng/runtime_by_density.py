"""Plot recorded heuristic wall times for the eight-vertex geng suite."""

import json
from collections import defaultdict
from pathlib import Path
from statistics import median

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt

from analyze import describe_graph
from run import SWAP_RUNS


STUDY = Path(__file__).resolve().parent
FIGURES = STUDY.parents[2] / "presentation" / "figures"
HEURISTICS = {"h1": "H1 · Randomized degree", "h2": "H2 · GNN-assisted"}
TYPES = {True: ("Bipartite", "#20538A", "o-"), False: ("Nonbipartite", "#A74724", "s-")}


def summarize(source):
    groups = defaultdict(list)
    with source.open(encoding="utf-8") as file:
        settings = json.loads(next(file))["settings"]
        for line in file:
            row = json.loads(line)
            graph = describe_graph(row)
            for name in HEURISTICS:
                trials = [trial for trial in row["trials"] if trial["heuristic"] == name]
                if len(trials) != len(settings["seeds"]) or any(trial["time"] <= 0 for trial in trials):
                    raise ValueError(f"Invalid timing trials for {row['graph_id']} and {name}")
                times = median(trial["time"] for trial in trials) * 1_000_000
                attempts = median(trial["attempts"] for trial in trials)
                groups[name, graph["m"], graph["bipartite"]].append((times, attempts))

    points = []
    for (name, edges, bipartite), graphs in sorted(groups.items()):
        if min(len(graphs), len(groups.get((name, edges, not bipartite), []))) < 5:
            continue
        points.append({"heuristic": name, "edges": edges, "bipartite": bipartite, "graphs": len(graphs),
                       "median_microseconds": median(time for time, _ in graphs),
                       "median_attempts": median(attempts for _, attempts in graphs)})
    return {"vertices": 8, "seeds": settings["seeds"], "attempt_limit": settings["attempt_limit"], "points": points}


def plot(data):
    points = data["points"]
    edges = sorted({row["edges"] for row in points})
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.4), sharey=True)
    for axis, (name, title) in zip(axes, HEURISTICS.items(), strict=True):
        for bipartite, (label, color, style) in TYPES.items():
            series = [row for row in points if row["heuristic"] == name and row["bipartite"] == bipartite]
            axis.plot([row["edges"] for row in series], [row["median_microseconds"] for row in series],
                      style, color=color, linewidth=2, markersize=4, label=label)
        axis.set(title=title, xlabel="Edges per graph", xticks=edges)
        axis.set_ylim(bottom=0)
        axis.grid(axis="y", alpha=0.24)
        axis.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Median wall time (µs)")
    fig.suptitle("Heuristic runtime by graph type and density", x=0.09, ha="left", weight="bold", fontsize=17)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.082, 0.89),
               ncols=2, frameon=False)
    fig.subplots_adjust(left=0.09, right=0.98, top=0.74, bottom=0.23, wspace=0.16)
    fig.text(0.09, 0.09, f"Eight vertices · {len(data['seeds'])} timings per graph · at least five graphs of each type per edge count",
             color="#475569", fontsize=9)
    fig.text(0.09, 0.045, f"H1 runs {data['attempt_limit']} constructions · H2 can stop early · timing includes profiling",
             color="#475569", fontsize=9)
    fig.savefig(FIGURES / "geng-runtime-by-density-and-type.png", dpi=220)
    plt.close(fig)


def main():
    data = summarize(SWAP_RUNS / "n8.jsonl")
    (STUDY / "runtime-by-density-and-type.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    plot(data)


if __name__ == "__main__":
    main()
