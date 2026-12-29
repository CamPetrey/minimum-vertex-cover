"""Compare three orders for trying only single GNN score swaps."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import gzip
from itertools import combinations, islice
import json
from pathlib import Path
from random import Random

from analyze import write_csv
from larger_retry_study import FAMILIES, SIZES, certified_graph
from retry_study import score_pairs, swap
from run import SEEDS, SWAP_RUNS, check_cover, decode_graph6
from mvc.gnn.model import cover_from_scores, score_vertices
from mvc.gnn.weights import frozen_model

CHECKPOINTS = {"Small": (0, 1, 2, 4, 8, 16, 30), "Large": (0, 8, 30, 60, 120)}
POLICIES = ("lexicographic", "removal_priority", "random")


def inputs(samples, data_dir):
    with gzip.open(data_dir / "retry-policies.jsonl.gz", "rt", encoding="utf-8") as file:
        next(file)
        for line in file:
            row = json.loads(line)
            yield "Small", row["graph_id"], row["n"], row["graph6"], row["optimum"], min(row["initial_sizes"])
    for n in SIZES:
        for family in FAMILIES:
            for index in range(samples):
                yield "Large", f"{n}-{family}-{index}", n, (n, family, index), None, None


def policy_pairs(scores, removed, policy, seed):
    if policy == "removal_priority":
        return score_pairs(scores, removed)
    ranking = sorted(range(len(scores)), key=lambda v: (scores[v], v))
    pairs = ((u, v) for u, v in combinations(ranking, 2) if scores[u] != scores[v])
    if policy == "lexicographic":
        return pairs
    shuffled = list(pairs)
    Random(seed).shuffle(shuffled)
    return shuffled


def evaluate(case):
    group, name, n, instance, optimum, initial = case
    row = {"group": group, "graph_id": name, "n": n, "optimum": optimum, "initial": initial, "trials": []}
    if group == "Small" and initial == optimum:
        return row
    if group == "Small":
        graph = decode_graph6(instance)
    else:
        graph, optimum, seed = certified_graph(instance)
        row.update(optimum=optimum, graph_seed=seed, family=instance[1])
    scores = score_vertices(graph, frozen_model())
    removed = []
    degree = cover_from_scores(graph, [graph.degree(v) for v in range(n)])
    learned = cover_from_scores(graph, scores, removal_order=removed)
    check_cover(graph, degree, len(degree), optimum)
    check_cover(graph, learned, len(learned), optimum)
    start = min(len(degree), len(learned))
    if initial is not None and start != initial:
        raise ValueError(f"Shared covers changed for {name}")
    row["initial"] = start
    if start == optimum:
        return row
    cap = CHECKPOINTS[group][-1]
    for policy in POLICIES:
        for seed in SEEDS:
            sizes = []
            best = start
            for pair in islice(policy_pairs(scores, removed, policy, seed), cap):
                candidate = cover_from_scores(graph, swap(scores, pair))
                sizes.append(len(candidate))
                if len(candidate) < best:
                    best = len(candidate)
                    check_cover(graph, candidate, best, optimum)
                if best == optimum:
                    break
            row["trials"].append({"policy": policy, "seed": seed, "sizes": sizes})
    return row


def run(samples, jobs, data_dir):
    graphs, hard, misses, gap_sum = Counter(), Counter(), Counter(), Counter()
    raw = data_dir / "pure-swap-trials.jsonl.gz"
    temporary = raw.with_suffix(".tmp")
    with ProcessPoolExecutor(max_workers=jobs) as pool, gzip.open(temporary, "wt", encoding="utf-8") as file:
        for i, row in enumerate(pool.map(evaluate, inputs(samples, data_dir), chunksize=16), 1):
            file.write(json.dumps(row, separators=(",", ":")) + "\n")
            group, n, opt = row["group"], row["n"], row["optimum"]
            groups = ("All", str(n))
            if group == "Large":
                groups += (row["family"],)
            for key in groups:
                graphs[group, key] += 1
                if row["trials"]:
                    hard[group, key] += len(SEEDS)
                for t in row["trials"]:
                    for budget in CHECKPOINTS[group]:
                        gap = min([row["initial"], *t["sizes"][:budget]]) - opt
                        cell = group, key, t["policy"], budget
                        misses[cell] += gap > 0
                        gap_sum[cell] += gap
            if i % 5000 == 0:
                print(f"{i:,} graphs checked", flush=True)
    temporary.replace(raw)
    rows = []
    for (group, split), count in graphs.items():
        for policy in POLICIES:
            for budget in CHECKPOINTS[group]:
                cell = group, split, policy, budget
                rows.append({"group": group, "split": split, "policy": policy, "retries": budget,
                             "graphs": count, "hard_trials": hard[group, split], "misses": misses[cell],
                             "hard_miss_rate": misses[cell] / hard[group, split] if hard[group, split] else 0,
                             "mean_gap": gap_sum[cell] / (count * len(SEEDS))})
    write_csv(data_dir / "pure-swap-results.csv", rows)
    (data_dir / "pure-swap-results.json").write_text(json.dumps({"rows": rows}, indent=2) + "\n", encoding="utf-8")
    print(f"{graphs['Small', 'All']:,} small and {graphs['Large', 'All']:,} larger graphs", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=150, help="graphs per family at each size")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--input-dir", type=Path, default=SWAP_RUNS)
    args = parser.parse_args()
    if not 1 <= args.samples <= 1000 or args.jobs < 1:
        parser.error("use between 1 and 1,000 samples per family and at least one job")
    run(args.samples, args.jobs, args.input_dir)
