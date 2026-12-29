"""Compare research-only GNN retry policies at matched candidate budgets."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
from functools import partial
import gzip
from itertools import chain, islice
import json
from math import inf
from pathlib import Path
from random import Random
import subprocess
from time import process_time_ns

from run import EXPECTED_GRAPHS, SEEDS, SWAP_RUNS, check_cover, decode_graph6, exhaustive
from mvc.gnn.model import cover_from_scores, score_vertices
from mvc.gnn.weights import frozen_model

CHECKPOINTS = (0, 1, 2, 4, 8, 16, 30)
POLICIES = ("noise", "defer_first", "defer_removed", "random_pairs", "anchor_random", "ordered_pairs", "hybrid")
NOISE_LEVELS = (0.15, 0.5, 1.5)
NINE_POPULATION = 274_668
NINE_SAMPLE_SEED = 412
NINE_HOLDOUT_SEED = 413


def inputs(sample_size, holdout_size, data_dir):
    for n, count in EXPECTED_GRAPHS.items():
        with (data_dir / f"n{n}.jsonl").open(encoding="utf-8") as file:
            next(file)
            index = 0
            for index, line in enumerate(file, 1):
                row = json.loads(line)
                saved = [trial["attempt_sizes"][:2] for trial in row["trials"] if trial["heuristic"] == "h2"]
                yield row["graph_id"], row["graph6"], row["optimum"]["size"], saved, str(n)
            if index != count:
                raise ValueError(f"Expected {count} graphs for n={n}, found {index}")
    selected = set(Random(NINE_SAMPLE_SEED).sample(range(NINE_POPULATION), sample_size))
    remaining = [i for i in range(NINE_POPULATION) if i not in selected]
    holdout = Random(NINE_HOLDOUT_SEED).sample(remaining, holdout_size)
    lines = subprocess.check_output(["geng", "-q", "9"], encoding="ascii").splitlines()
    if len(lines) != NINE_POPULATION:
        raise ValueError(f"Expected {NINE_POPULATION} graphs for n=9, found {len(lines)}")
    for group, indices in (("9", selected), ("Holdout 9", holdout)):
        for index in sorted(indices):
            yield f"geng_n9_g{index:06d}", lines[index], None, None, group


def score_pairs(scores, removed, *, random_partners=None):
    rank = sorted(range(len(scores)), key=lambda v: (scores[v], v))
    anchors = [*removed, *(v for v in rank if v not in removed)]
    seen = set()
    for u in anchors:
        partners = list(reversed(rank))
        if random_partners is not None:
            random_partners.shuffle(partners)
        for v in partners:
            pair = (min(u, v), max(u, v))
            if scores[u] != scores[v] and pair not in seen:
                seen.add(pair)
                yield pair


def swap(scores, pair):
    u, v = pair
    candidate = scores.copy()
    candidate[u], candidate[v] = candidate[v], candidate[u]
    return candidate


def retry_scores(scores, removed, seed, policy, *, retry_limit=CHECKPOINTS[-1]):
    if policy in ("defer_first", "defer_removed"):
        vertices = removed[:1] if policy == "defer_first" else removed
        last = max(range(len(scores)), key=lambda u: (scores[u], u))
        for v in vertices:
            if v == last:
                continue
            candidate = scores.copy()
            candidate[v] = inf
            yield candidate
    elif policy != "noise":
        rng = Random(seed) if policy == "anchor_random" else None
        pairs = score_pairs(scores, removed, random_partners=rng)
        if policy == "random_pairs":
            shuffled = list(pairs)
            Random(seed).shuffle(shuffled)
            pairs = shuffled
        if policy == "hybrid":
            pairs = islice(pairs, 8)
        for pair in pairs:
            yield swap(scores, pair)
    rng = Random(seed)
    for attempt in range(retry_limit):
        noise = NOISE_LEVELS[attempt % len(NOISE_LEVELS)]
        yield [score + rng.uniform(-noise, noise) for score in scores]


def evaluate(instance):
    graph_id, graph6, optimum, saved, group = instance
    graph = decode_graph6(graph6)
    n = graph.num_vertices
    if optimum is None:
        exact, _ = exhaustive.solve(graph, argparse.Namespace())
        optimum = exact["size"]
        check_cover(graph, exact["vertices"], optimum)
    removed = []
    degree_cover = cover_from_scores(graph, [graph.degree(v) for v in range(n)])
    scores = score_vertices(graph, frozen_model())
    gnn_cover = cover_from_scores(graph, scores, removal_order=removed)
    check_cover(graph, degree_cover, len(degree_cover), optimum)
    check_cover(graph, gnn_cover, len(gnn_cover), optimum)
    initial = [len(degree_cover), len(gnn_cover)]
    if graph.edges and saved and any(row != initial for row in saved):
        raise ValueError(f"Starting covers disagree with H2 on {graph_id}")
    trials = []
    single_swap_audit = None
    # If either shared starting cover is already optimal, all policy gaps are zero.
    # The exact answer is used here only to avoid redundant measurement.
    if min(initial) > optimum:
        pairs = list(score_pairs(scores, removed))
        swap_sizes = []
        for pair in pairs:
            cover = cover_from_scores(graph, swap(scores, pair))
            check_cover(graph, cover, len(cover), optimum)
            swap_sizes.append(len(cover))
        single_swap_audit = {"pairs": len(pairs), "best": min([*initial, *swap_sizes])}
        for seed in SEEDS:
            for policy in POLICIES:
                generator = retry_scores(scores, removed, seed, policy)
                sizes = []
                total = 0
                for _ in range(CHECKPOINTS[-1]):
                    start = process_time_ns()
                    cover = cover_from_scores(graph, next(generator))
                    total += process_time_ns() - start
                    check_cover(graph, cover, len(cover), optimum)
                    sizes.append(len(cover))
                trials.append({"seed": seed, "policy": policy, "retry_cover_sizes": sizes, "cpu_ns": total})
    return {"graph_id": graph_id, "graph6": graph6, "n": n, "group": group, "optimum": optimum,
            "initial_sizes": initial, "retries": trials, "single_swap_audit": single_swap_audit}


def summarize(results, trial_counts, durations, graph_totals):
    rows = []
    for group in ("All", *(group for group in graph_totals if group != "All")):
        count = graph_totals[group]
        all_trials = count * len(SEEDS)
        hard_trials = trial_counts[group]
        for policy in POLICIES:
            for k in CHECKPOINTS:
                gaps = results[group, policy, k]
                misses, gap_sum = gaps
                rows.append({"group": group, "policy": policy, "retries": k,
                             "graphs": count, "trials": all_trials, "hard_trials": hard_trials,
                             "misses": misses, "miss_rate": misses / all_trials,
                             "hard_miss_rate": misses / hard_trials if hard_trials else 0,
                             "mean_gap": gap_sum / all_trials,
                             "retry_cpu_us": durations[group, policy] / (1000 * hard_trials) if hard_trials else 0})
    return rows


def run(sample_size, holdout_size, jobs, data_dir):
    settings = {"n9_sample_seed": NINE_SAMPLE_SEED, "n9_population": NINE_POPULATION,
                "n9_sample": sample_size, "n9_holdout_seed": NINE_HOLDOUT_SEED, "n9_holdout": holdout_size,
                "seeds": SEEDS, "checkpoints": CHECKPOINTS}
    results = defaultdict(lambda: [0, 0])
    trial_counts = defaultdict(int)
    durations = defaultdict(int)
    graph_totals = defaultdict(int)
    audit = defaultdict(int)
    output = data_dir / "retry-policies.jsonl.gz"
    pending = output.with_suffix(".tmp")
    with ProcessPoolExecutor(max_workers=jobs) as pool, gzip.open(pending, "wt", encoding="utf-8") as file:
        file.write(json.dumps({"settings": settings}) + "\n")
        instances = inputs(sample_size, holdout_size, data_dir)
        for count, row in enumerate(pool.map(evaluate, instances, chunksize=32), 1):
            groups = ("Holdout 9",) if row["group"] == "Holdout 9" else ("All", row["group"])
            for group in groups:
                graph_totals[group] += 1
            file.write(json.dumps(row, separators=(",", ":")) + "\n")
            optimum = row["optimum"]
            if "All" in groups and row["single_swap_audit"] is not None:
                audit["graphs"] += 1
                audit["above_optimum"] += row["single_swap_audit"]["best"] > optimum
                audit["more_than_30_pairs"] += row["single_swap_audit"]["pairs"] > 30
            for trial in row["retries"]:
                policy = trial["policy"]
                for group in groups:
                    trial_counts[group] += policy == "noise"
                    durations[group, policy] += trial["cpu_ns"]
                    best = min(row["initial_sizes"])
                    for k, size in enumerate(chain((best,), trial["retry_cover_sizes"])):
                        best = min(best, size)
                        if k in CHECKPOINTS:
                            cell = results[group, policy, k]
                            cell[0] += best > optimum
                            cell[1] += best - optimum
            if count % 2000 == 0:
                print(f"{count:,} graphs checked", flush=True)
    pending.replace(output)
    rows = summarize(results, trial_counts, durations, graph_totals)
    with (data_dir / "retry-policy-results.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = {"settings": settings, "rows": rows, "full_single_swap_audit": audit}
    (data_dir / "retry-policy-results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"{graph_totals['All']:,} main graphs and {graph_totals['Holdout 9']:,} held-out graphs checked", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample-n9", type=int, default=8192)
    parser.add_argument("--holdout-n9", type=int, default=8192)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--input-dir", type=Path, default=SWAP_RUNS)
    args = parser.parse_args()
    if args.jobs < 1 or min(args.sample_n9, args.holdout_n9) < 0 or args.sample_n9 + args.holdout_n9 > NINE_POPULATION:
        parser.error("use a positive job count and sample sizes within the nine-vertex population")
    run(args.sample_n9, args.holdout_n9, args.jobs, args.input_dir)
