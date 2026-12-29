"""Trace which missing edges in dense balanced bipartite graphs trap H2."""

import argparse
from collections import Counter
from itertools import combinations, groupby, permutations, product
import json
from pathlib import Path
from statistics import mean

from analyze import write_csv
from follow_up import box_stats
from run import SEEDS, SWAP_RUNS, TIME_LIMIT, check_cover, decode_graph6, exhaustive, heuristic2
from course.common.graph import Graph
from mvc.gnn.model import score_vertices
from mvc.gnn.weights import frozen_model

PATTERNS = {
    (): "Complete",
    (1, 1): "One missing edge",
    (1, 1, 1, 1): "Two disjoint edges",
    (2, 1, 1): "Two edges share an endpoint",
    (1, 1, 1, 1, 1, 1): "Three disjoint edges",
    (2, 1, 1, 1, 1): "Two touching, one separate",
    (2, 2, 1, 1): "Three-edge path",
    (3, 1, 1, 1): "Three edges share one endpoint",
}


def relabeling_example(attempt_limit):
    graph6 = "G?zVf_"
    graph = decode_graph6(graph6)
    new_ids = (3, 4, 1, 7, 6, 0, 2, 5)
    relabeled = Graph.from_edges(graph.num_vertices, [(new_ids[u], new_ids[v]) for u, v in graph.edges])
    seed = SEEDS[0]
    args = argparse.Namespace(seed=seed, time_budget=TIME_LIMIT)
    labelings = []
    for variant in (graph, relabeled):
        exact, _ = exhaustive.solve(variant, args)
        solution, stats = heuristic2.solve(variant, args, max_attempts=attempt_limit, record_choices=True)
        check_cover(variant, solution["vertices"], solution["size"], exact["size"])
        labelings.append({"optimum": exact["size"], "first_gnn_size": stats["gnn_first_size"],
                          "final_size": solution["size"], "gnn_removal_order": stats["gnn_removal_order"]})
    return {"graph6": graph6, "seed": seed, "new_ids": new_ids,
            "original": labelings[0], "relabeled": labelings[1]}


def balanced_sides(graph):
    colors = {0: 0}
    visits = [0]
    for u in visits:
        for v in graph.neighbors(u):
            if v not in colors:
                colors[v] = 1 - colors[u]
                visits.append(v)
            elif colors[u] == colors[v]:
                return None
    if Counter(colors.values()) != {0: 4, 1: 4}:
        return None
    return tuple(tuple(sorted(v for v, side in colors.items() if side == i)) for i in range(2))


def independent_sets(graph):
    return [frozenset(vertices) for size in range(graph.num_vertices + 1)
            for vertices in combinations(range(graph.num_vertices), size)
            if all(not (u in vertices and v in vertices) for u, v in graph.edges)]


def tie_range(graph):
    scores = score_vertices(graph, frozen_model())
    ranked = sorted(range(graph.num_vertices), key=lambda v: (scores[v], v))
    possible = {frozenset()}
    for _, group in groupby(ranked, key=lambda v: scores[v]):
        new = set()
        for order in permutations(group):
            for initial in possible:
                removed = set(initial)
                for v in order:
                    if removed.isdisjoint(graph.neighbors(v)):
                        removed.add(v)
                new.add(frozenset(removed))
        possible = new
    cover_sizes = [graph.num_vertices - len(removed) for removed in possible]
    return min(cover_sizes), max(cover_sizes)


def trace(row, graph, sides):
    left, right = sides
    missing = [(i, j) for i, j in product(range(4), repeat=2) if not graph.has_edge(left[i], right[j])]
    degree = Counter(v for i, j in missing for v in (left[i], right[j]))
    signature = tuple(sorted(degree.values(), reverse=True))
    opt = row["optimum"]["size"]
    independent = independent_sets(graph)
    max_removals = max(map(len, independent))
    if max_removals != 8 - opt:
        raise ValueError(f"Exact cover disagrees with independent set for {row['graph_id']}")
    maxima = [s for s in independent if len(s) == max_removals]
    h1 = [trial for trial in row["trials"] if trial["heuristic"] == "h1"]
    h2 = [trial for trial in row["trials"] if trial["heuristic"] == "h2"]
    removed = h2[0]["gnn_removal_order"]
    if any(trial["gnn_removal_order"] != removed for trial in h2):
        raise ValueError(f"First GNN pass changed across seeds for {row['graph_id']}")
    crossing, cross_capacity, blocked = None, None, None
    for step in range(1, len(removed) + 1):
        prefix = set(removed[:step])
        if crossing is None and prefix.intersection(left) and prefix.intersection(right):
            crossing = step
            cross_capacity = max(len(s) for s in independent if prefix <= s)
        if blocked is None and all(not prefix <= s for s in maxima):
            blocked = step
    tie_min, tie_max = tie_range(graph)
    return {"graph6": row["graph6"], "graph_id": row["graph_id"], "missing_edges": len(missing),
            "missing_cells": missing, "missing_degree_sequence": signature,
            "pattern": PATTERNS.get(signature, "See missing cells"), "optimum": opt,
            "gnn_cover": h2[0]["gnn_first_size"], "gnn_removed": removed,
            "max_removals": max_removals, "first_mixed_step": crossing,
            "max_removals_after_crossing": cross_capacity, "first_irrecoverable_step": blocked,
            "tie_min_cover": tie_min, "tie_max_cover": tie_max,
            "h1_first_misses": sum(t["first_size"] > opt for t in h1),
            "h1_final_misses": sum(t["size"] > opt for t in h1),
            "h2_final_misses": sum(t["size"] > opt for t in h2)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=SWAP_RUNS)
    data_dir = parser.parse_args().input_dir
    rows = []
    average_gaps, best_gaps, first_gaps = [], [], []
    h2_trials = 0
    with (data_dir / "n8.jsonl").open(encoding="utf-8") as file:
        cap = json.loads(next(file))["settings"]["attempt_limit"]
        for line in file:
            row = json.loads(line)
            opt = row["optimum"]["size"]
            for trial in row["trials"]:
                if trial["heuristic"] != "h2":
                    continue
                h2_trials += 1
                candidates = trial["attempt_sizes"]
                if min(candidates[:2]) > opt:
                    average_gaps.append(mean(candidates) - opt)
                    best_gaps.append(min(candidates) - opt)
                    first_gaps.append(trial["gnn_first_size"] - opt)
            if len(row["edges"]) >= 10:
                graph = decode_graph6(row["graph6"])
                sides = balanced_sides(graph)
                if sides:
                    rows.append(trace(row, graph, sides))
    rows.sort(key=lambda row: (row["missing_edges"], row["missing_degree_sequence"], row["graph_id"]))
    write_csv(data_dir / "missing-edge-patterns.csv", rows)
    box = box_stats(average_gaps)
    distribution = {"selected_trials": len(average_gaps), "total_trials": h2_trials,
                    "best_mean": mean(best_gaps), "first_mean": mean(first_gaps), **box}
    data = {"patterns": rows, "distribution": distribution, "relabeling": relabeling_example(cap)}
    (data_dir / "trap-study.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
