"""Plot Heuristic 1 trial sizes at successive time budgets. Requires matplotlib."""

import sys
from argparse import ArgumentParser, Namespace
from collections import Counter
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from time import perf_counter

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from course.common.graph import Graph
from course.common.graph_io import read_graph
from mvc.algorithms.bound import lower_bound
from mvc.algorithms.heuristic1 import solve
from mvc.algorithms.verifier import is_vertex_cover


@dataclass
class SearchSnapshot:
    best: dict
    best_seed: int
    attempts: int
    sizes: Counter[int]


def benchmark_cases():
    public = REPO_ROOT / "tests/public/minimum_vertex_cover/instances"
    yield "60-vertex cycle", read_graph(public / "algorithms_cycle60.txt"), 30

    instances = REPO_ROOT / "benchmarks/minimum_vertex_cover/instances"
    for n, optimum, suite in (
        (120, 40, "quality"),
        (500, 150, "scale"),
        (2_000, 600, "scale"),
    ):
        graph = read_graph(instances / f"{suite}_bipartite_n{n}_k{optimum}.txt")
        yield f"{n:,}-vertex planted bipartite graph", graph, optimum


def run_trials(graph: Graph, budgets: list[float]) -> list[SearchSnapshot]:
    """Record the cumulative results of one search at each time budget."""
    best = None
    best_seed = 0
    attempts = 0
    sizes: Counter[int] = Counter()
    snapshots = []
    start = perf_counter()

    for seconds in budgets:
        # Finish any trial already in progress when the budget expires.
        while best is None or perf_counter() - start < seconds:
            seed = attempts
            solution, _ = solve(graph, Namespace(seed=seed))
            attempts += 1

            size = solution["size"]
            vertices = solution["vertices"]
            if (
                size != len(vertices)
                or size != len(set(vertices))
                or not is_vertex_cover(graph, vertices, size)
            ):
                raise AssertionError(
                    f"Seed {seed} returned an invalid cover: {solution}"
                )

            sizes[size] += 1
            if best is None or size < best["size"]:
                best = solution
                best_seed = seed

        snapshots.append(SearchSnapshot(best, best_seed, attempts, sizes.copy()))

    return snapshots


def save_plot(figure, axes, budgets, results, output: Path) -> None:
    from matplotlib.cbook import boxplot_stats
    from matplotlib.ticker import MaxNLocator
    from numpy import repeat

    blue = "#23618B"
    orange = "#B35017"
    labels = [f"{seconds:g} s" for seconds in budgets]
    positions = range(1, len(budgets) + 1)

    for axis, (title, bound, snapshots) in zip(axes.flat, results):
        stats = []
        for snapshot in snapshots:
            sizes, counts = zip(*snapshot.sizes.items())
            stats.append(boxplot_stats(repeat(sizes, counts), whis=(0, 100))[0])

        boxplot = axis.bxp(
            stats,
            positions=[position - 0.12 for position in positions],
            widths=0.42,
            patch_artist=True,
            showfliers=False,
            manage_ticks=False,
            boxprops={"facecolor": "#CAE1EF", "edgecolor": blue},
            whiskerprops={"color": blue},
            capprops={"color": blue},
            medianprops={"color": blue, "linewidth": 2},
        )
        (best_line,) = axis.plot(
            [position + 0.17 for position in positions],
            [snapshot.best["size"] for snapshot in snapshots],
            color=orange,
            marker="D",
            markersize=4,
            zorder=4,
            label="Best cover so far",
        )
        axis.set_title(f"{title} · optimum {bound:,}", loc="left")
        axis.set_xticks(positions, labels)
        axis.set_xlim(0.5, len(budgets) + 0.5)
        axis.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
        smallest = min(stat["whislo"] for stat in stats)
        largest = max(stat["whishi"] for stat in stats)
        padding = max(1, (largest - smallest) * 0.12)
        axis.set_ylim(smallest - padding, largest + padding)
        axis.set_axisbelow(True)
        axis.grid(axis="y", alpha=0.2)
        axis.spines[["top", "right"]].set_visible(False)

    box = boxplot["boxes"][0]
    box.set_label("Cover sizes per solver call · whiskers show min–max")
    figure.legend(
        handles=[box, best_line],
        loc="outside lower center",
        ncols=2,
        frameon=False,
    )
    figure.suptitle("Randomized vertex cover across time budgets", fontsize=17)
    figure.supylabel("Vertex cover size · panel-specific scale")
    figure.savefig(output, dpi=160)


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--seconds",
        type=float,
        nargs="+",
        default=[1.0, 30.0, 60.0],
        help="increasing search budgets per graph (default: 1 30 60)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "presentation/figures/h1_comparison.png",
        help="output path for the comparison plot",
    )
    args = parser.parse_args()
    budgets = args.seconds
    if any(not isfinite(seconds) or seconds <= 0 for seconds in budgets):
        parser.error("--seconds values must be positive and finite")
    if any(first >= second for first, second in zip(budgets, budgets[1:])):
        parser.error("--seconds values must be in strictly increasing order")

    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    results = []
    for title, graph, optimum in benchmark_cases():
        print(
            f"Computing lower bound for {title} ({len(graph.edges):,} edges)",
            flush=True,
        )
        bound = lower_bound(graph)
        if bound != optimum:
            raise AssertionError(
                f"{title} has matching bound {bound}, expected {optimum}"
            )
        print(f"Running {title} for {budgets[-1]:g} s", flush=True)
        snapshots = run_trials(graph, budgets)
        for seconds, snapshot in zip(budgets, snapshots):
            size = snapshot.best["size"]
            gap = size - bound
            if gap < 0:
                raise AssertionError(
                    f"{title} has a valid cover of size {size} below the lower bound {bound}"
                )
            print(
                f"  {seconds:g} s: best size={size}, lower bound={bound}, gap={gap}, "
                f"best seed={snapshot.best_seed}, solver calls={snapshot.attempts:,}"
            )
        results.append((title, bound, snapshots))

    figure, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
    save_plot(figure, axes, budgets, results, args.output)
    plt.close(figure)
    print(f"Saved {args.output}")


if __name__ == "__main__":
    main()
