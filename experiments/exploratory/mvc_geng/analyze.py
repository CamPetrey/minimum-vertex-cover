"""Summarize cover gaps and characterize the corresponding graph structures."""

import argparse
from collections import Counter, defaultdict
import csv
from itertools import combinations
import json
from pathlib import Path

from run import EXPECTED_GRAPHS, SWAP_RUNS


def describe_graph(row):
    n = row["n"]
    adjacency = [set() for _ in range(n)]
    for u, v in row["edges"]:
        adjacency[u].add(v)
        adjacency[v].add(u)
    colors = {}
    components = []
    bipartite = True
    for root in range(n):
        if root in colors:
            continue
        group = [root]
        colors[root] = 0
        for u in group:
            for v in adjacency[u]:
                if v not in colors:
                    group.append(v)
                    colors[v] = 1 - colors[u]
                elif colors[u] == colors[v]:
                    bipartite = False
        components.append(len(group))
    degree = sorted(map(len, adjacency))
    triangles = sum(w > v for u, v in row["edges"] for w in adjacency[u] & adjacency[v])
    return {
        "n": n, "m": len(row["edges"]), "degrees": degree,
        "components": sorted(components), "bipartite": bipartite,
        "leaves": degree.count(1), "isolates": degree.count(0), "triangles": triangles,
        "max_degree_tied": degree.count(degree[-1]) > 1,
    }


def tally(counter, trials, optimum):
    counter.update(graphs=1, trials=len(trials))
    for stage, field in (("first", "first_size"), ("gnn", "gnn_first_size"), ("final", "size")):
        gaps = [trial[field] - optimum for trial in trials if trial.get(field) is not None]
        misses = sum(gap > 0 for gap in gaps)
        counter.update({f"{stage}_trials": len(gaps), f"{stage}_misses": misses})
        counter[f"{stage}_max_gap"] = max(counter[f"{stage}_max_gap"], max(gaps, default=0))
        counter[f"{stage}_graphs_any_miss"] += misses > 0
        counter[f"{stage}_graphs_all_miss"] += bool(gaps) and misses == len(gaps)


def add_case_details(row, structure):
    optimum = row["optimum"]["size"]
    best_covers = [
        cover for cover in combinations(range(row["n"]), optimum)
        if all(u in cover or v in cover for u, v in row["edges"])
    ]
    for trial in row["trials"]:
        if trial["heuristic"] == "h1":
            orders = (("first", trial["first_choices"], True),)
        else:
            orders = (("degree", trial["degree_removal_order"], False),
                      ("gnn", trial["gnn_removal_order"], False))
        for stage, order, adding in orders:
            choices = set()
            for step, vertex in enumerate(order or (), 1):
                choices.add(vertex)
                if adding:
                    can_reach_optimum = any(choices.issubset(cover) for cover in best_covers)
                else:
                    can_reach_optimum = any(choices.isdisjoint(cover) for cover in best_covers)
                if not can_reach_optimum:
                    trial[f"{stage}_first_incompatible_choice"] = {"step": step, "vertex": vertex}
                    break
    return {**row, "structure": structure, "all_optimal_covers": best_covers}


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def matched_bipartite_rates(grouped):
    """Equalize edge-count weights between the bipartite and other groups."""
    rows = []
    for n in EXPECTED_GRAPHS:
        for name in ("h1", "h2"):
            edges = []
            weight_sum = bipartite_miss = other_miss = 0
            for m in range(n * (n - 1) // 2 + 1):
                yes = grouped.get((n, m, name, "bipartite", True), Counter())
                no = grouped.get((n, m, name, "bipartite", False), Counter())
                weight = min(yes["graphs"], no["graphs"])
                if weight < 5:
                    continue
                edges.append(m)
                weight_sum += weight
                bipartite_miss += weight * yes["first_misses"] / yes["first_trials"]
                other_miss += weight * no["first_misses"] / no["first_trials"]
            if weight_sum:
                rows.append({"n": n, "heuristic": name, "edge_counts": edges,
                             "bipartite_miss_rate": bipartite_miss / weight_sum,
                             "other_miss_rate": other_miss / weight_sum})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=SWAP_RUNS,
                        help="directory for the raw trials and resulting summaries")
    data_dir = parser.parse_args().input_dir
    overall = defaultdict(Counter)
    grouped = defaultdict(Counter)
    settings = {}
    graph_rows = []
    final_miss_cases = []
    redundant_first_misses = Counter()
    for n, expected in EXPECTED_GRAPHS.items():
        with (data_dir / f"n{n}.jsonl").open(encoding="utf-8") as file:
            settings[n] = json.loads(next(file))["settings"]
            graphs = 0
            for line in file:
                graphs += 1
                row = json.loads(line)
                structure = describe_graph(row)
                m = structure["m"]
                optimum = row["optimum"]["size"]
                features = {
                    "connected": len(structure["components"]) == 1,
                    "has_leaf": structure["leaves"] > 0,
                    "bipartite": structure["bipartite"],
                    "triangle_free": structure["triangles"] == 0,
                    "max_degree_tied": structure["max_degree_tied"],
                }
                graph_row = {"graph_id": row["graph_id"], "graph6": row["graph6"],
                             "optimum": optimum, **structure}
                for name in ("h1", "h2"):
                    trials = [trial for trial in row["trials"] if trial["heuristic"] == name]
                    if tuple(trial["seed"] for trial in trials) != tuple(settings[n]["seeds"]):
                        raise ValueError(f"Unexpected seeds for {row['graph_id']} {name}")
                    tally(overall[n, name], trials, optimum)
                    tally(grouped[n, m, name, "all", True], trials, optimum)
                    for feature, state in features.items():
                        tally(grouped[n, m, name, feature, state], trials, optimum)
                    graph_row[f"{name}_first_misses"] = sum(t["first_size"] > optimum for t in trials)
                    graph_row[f"{name}_final_misses"] = sum(t["size"] > optimum for t in trials)
                    if name == "h1":
                        for trial in trials:
                            if trial["first_size"] <= optimum:
                                continue
                            cover = set(trial["first_choices"])
                            redundant_first_misses[n] += any(
                                all(u in remaining or v in remaining for u, v in row["edges"])
                                for remaining in (cover - {v} for v in cover)
                            )
                graph_rows.append(graph_row)
                if graph_row["h1_final_misses"] or graph_row["h2_final_misses"]:
                    final_miss_cases.append(add_case_details(row, structure))
            if graphs != expected:
                raise ValueError(f"n={n}: expected {expected} graphs, got {graphs}")
    write_csv(data_dir / "graph-features.csv", graph_rows)
    write_csv(data_dir / "structure-by-edge-count.csv", [
        {"n": n, "m": m, "heuristic": name, "feature": feature, "present": state, **counts}
        for (n, m, name, feature, state), counts in sorted(grouped.items())
    ])
    summary = [{"n": n, "heuristic": name, **counts} for (n, name), counts in sorted(overall.items())]
    summary_data = {"settings": settings, "results": summary,
                    "matched_bipartite_first_misses": matched_bipartite_rates(grouped),
                    "h1_first_misses_with_redundant_vertex": redundant_first_misses}
    (data_dir / "summary.json").write_text(json.dumps(summary_data, indent=2) + "\n")
    (data_dir / "final-miss-cases.json").write_text(json.dumps(final_miss_cases, indent=2) + "\n")


if __name__ == "__main__":
    main()
