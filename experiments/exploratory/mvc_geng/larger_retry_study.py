"""Test the existing retry policies on larger graphs with certified optima."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from pathlib import Path
from random import Random
from time import process_time_ns

from analyze import write_csv
from retry_study import retry_scores
from run import SEEDS, SWAP_RUNS, check_cover
from course.common.graph import Graph
from mvc.gnn.model import cover_from_scores, score_vertices
from mvc.gnn.study_data import _connected_cliques
from mvc.gnn.weights import frozen_model

SIZES = (16, 32, 64, 128)
FAMILIES = ("Dense bipartite", "Connected cliques")
POLICIES = ("noise", "ordered_pairs", "random_pairs", "hybrid")
BUDGETS = (0, 8, 30, 60, 120)


def dense_bipartite(n, seed, index):
    rng = Random(seed)
    vertices = list(range(n))
    rng.shuffle(vertices)
    middle = n // 2
    left, right = vertices[:middle], vertices[middle:]
    probability = (0.65, 0.8, 0.95)[index % 3]
    # The matching forces a cover of at least n/2, and the left side attains it.
    edges = set(zip(left, right))
    for u in left:
        for v in right:
            if rng.random() < probability:
                edges.add((u, v))
    graph = Graph.from_edges(n, edges)
    check_cover(graph, left, middle)
    return graph, middle


def certified_graph(case):
    n, family, index = case
    graph_seed = 809_000 + 10_000 * n + 1000 * FAMILIES.index(family) + index
    if family == "Dense bipartite":
        graph, opt = dense_bipartite(n, graph_seed, index)
    else:
        graph, opt = _connected_cliques(n, graph_seed, degree=(1, 3, 6)[index % 3])
    return graph, opt, graph_seed


def evaluate(case):
    n, family, index = case
    graph, opt, graph_seed = certified_graph(case)
    degrees = [graph.degree(v) for v in range(n)]
    degree = cover_from_scores(graph, degrees)
    scores = score_vertices(graph, frozen_model())
    removed = []
    learned = cover_from_scores(graph, scores, removal_order=removed)
    check_cover(graph, degree, len(degree), opt)
    check_cover(graph, learned, len(learned), opt)
    initial = min(len(learned), len(degree))
    trials = []
    if initial > opt:
        for seed in SEEDS:
            for policy in POLICIES:
                alternatives = retry_scores(scores, removed, seed, policy, retry_limit=BUDGETS[-1])
                best = initial
                gaps = {0: best - opt}
                total_time = 0
                for retry in range(1, BUDGETS[-1] + 1):
                    start = process_time_ns()
                    candidate = cover_from_scores(graph, next(alternatives))
                    total_time += process_time_ns() - start
                    if len(candidate) < best:
                        best = len(candidate)
                        check_cover(graph, candidate, best, opt)
                    if retry in BUDGETS:
                        gaps[retry] = best - opt
                trials.append({"seed": seed, "policy": policy, "gaps": gaps, "cpu_ns": total_time})
    return {"n": n, "family": family, "index": index, "graph_seed": graph_seed,
            "edges": len(graph.edges), "optimum": opt, "initial": initial, "trials": trials}


def run(samples, jobs, output_dir):
    totals = defaultdict(int)
    stats = defaultdict(lambda: [0, 0])
    timing = defaultdict(int)
    hard = defaultdict(int)
    if samples > 1000:
        raise ValueError("use at most 1,000 graphs per family and size for distinct graph seeds")
    cases = [(n, family, i) for n in SIZES for family in FAMILIES for i in range(samples)]
    raw = output_dir / "larger-retry-policies.jsonl.gz"
    with ProcessPoolExecutor(max_workers=jobs) as pool, gzip.open(raw.with_suffix(".tmp"), "wt", encoding="utf-8") as file:
        for i, row in enumerate(pool.map(evaluate, cases, chunksize=5), 1):
            file.write(json.dumps(row, separators=(",", ":")) + "\n")
            n = row["n"]
            for family in ("Both", row["family"]):
                totals[n, family] += len(SEEDS)
                if row["trials"]:
                    hard[n, family] += len(SEEDS)
                for trial in row["trials"]:
                    policy = trial["policy"]
                    timing[n, family, policy] += trial["cpu_ns"]
                    for budget, gap in trial["gaps"].items():
                        cell = stats[n, family, policy, budget]
                        cell[0] += gap > 0
                        cell[1] += gap
            if i % 100 == 0 or i == len(cases):
                print(f"{i:,}/{len(cases):,} larger graphs checked", flush=True)
    raw.with_suffix(".tmp").replace(raw)
    rows = []
    for (n, family), count in sorted(totals.items()):
        for policy in POLICIES:
            for budget in BUDGETS:
                misses, gap_sum = stats[n, family, policy, budget]
                rows.append({"n": n, "family": family, "policy": policy, "retries": budget,
                             "graphs": count // len(SEEDS), "trials": count, "hard_trials": hard[n, family],
                             "misses": misses, "miss_rate": misses / count, "mean_gap": gap_sum / count,
                             "cpu_us_at_120": timing[n, family, policy] / (1000 * hard[n, family]) if hard[n, family] else 0})
    write_csv(output_dir / "larger-retry-results.csv", rows)
    (output_dir / "larger-retry-results.json").write_text(json.dumps({"rows": rows}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=150, help="graphs per family at each size")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--output-dir", type=Path, default=SWAP_RUNS)
    args = parser.parse_args()
    if args.samples < 1 or args.jobs < 1:
        parser.error("use positive samples and jobs")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    run(args.samples, args.jobs, args.output_dir)
