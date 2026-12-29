"""Prepare density, candidate quality, and GNN failure data for the figures."""

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from statistics import mean, quantiles

from analyze import add_case_details, describe_graph, write_csv
from run import EXPECTED_GRAPHS, SWAP_RUNS
from course.common.graph6 import decode_graph6
from mvc.gnn.model import cover_from_scores, node_features, score_vertices
from mvc.gnn.weights import frozen_model

CASE_ID = "mvc_geng_n8_g004210"


def gap_stats(sizes, optimum):
    if not sizes:
        return {"best_gap": None, "mean_gap": None, "worst_gap": None}
    return {"best_gap": min(sizes) - optimum, "mean_gap": mean(sizes) - optimum,
            "worst_gap": max(sizes) - optimum}


def box_stats(gaps):
    q1, median, q3 = quantiles(gaps, n=4, method="inclusive")
    fence = 1.5 * (q3 - q1)
    inliers = [gap for gap in gaps if q1 - fence <= gap <= q3 + fence]
    low, high = min(inliers), max(inliers)
    outliers = Counter(gap for gap in gaps if gap < low or gap > high)
    return {
        "q1": q1, "median": median, "q3": q3, "low": low, "high": high,
        "mean": mean(gaps), "max": max(gaps),
        "outlier_values": [{"gap": gap, "trials": count} for gap, count in sorted(outliers.items())],
    }


def attempt_data(data_dir):
    table = []
    distributions = defaultdict(list)
    coverage = defaultdict(Counter)
    example = None
    for n, expected in EXPECTED_GRAPHS.items():
        with (data_dir / f"n{n}.jsonl").open(encoding="utf-8") as file:
            cap = json.loads(next(file))["settings"]["attempt_limit"]
            graphs = 0
            for line in file:
                graphs += 1
                row = json.loads(line)
                if row["graph_id"] == CASE_ID:
                    example = add_case_details(row, describe_graph(row))
                optimum = row["optimum"]["size"]
                for trial in row["trials"]:
                    sizes = trial["attempt_sizes"]
                    if not 1 <= len(sizes) <= cap:
                        raise ValueError(f"{row['graph_id']} has {len(sizes)} candidates with cap {cap}")
                    name = trial["heuristic"]
                    gaps = gap_stats(sizes, optimum)
                    for metric, gap in gaps.items():
                        distributions[n, name, metric].append(gap)
                    gnn_sizes = sizes[1:] if trial.get("gnn_first_size") is not None else []
                    if gnn_sizes:
                        degree_missed = trial["first_size"] > optimum
                        gnn_missed = gnn_sizes[0] > optimum
                        coverage[n].update(
                            eligible=1, degree_missed=degree_missed, gnn_missed=gnn_missed,
                            gnn_fixed=degree_missed and not gnn_missed,
                            gnn_only_missed=not degree_missed and gnn_missed,
                            gnn_candidates_missed=min(gnn_sizes) > optimum,
                        )
                    table.append({"n": n, "graph_id": row["graph_id"],
                                  "heuristic": name, "seed": trial["seed"], "optimum": optimum,
                                  "candidates": len(sizes), **gaps, "gnn_candidates": len(gnn_sizes),
                                  **{f"gnn_{key}": value for key, value in gap_stats(gnn_sizes, optimum).items()}})
            if graphs != expected:
                raise ValueError(f"n={n}: expected {expected} graphs, got {graphs}")
    if example is None:
        raise ValueError(f"Missing graph {CASE_ID}")
    write_csv(data_dir / "attempt-gaps.csv", table)
    boxes = [{"n": n, "heuristic": name, "metric": metric, "trials": len(gaps), **box_stats(gaps)}
             for (n, name, metric), gaps in sorted(distributions.items())]
    return boxes, coverage, example


def density_data(data_dir):
    groups = defaultdict(dict)
    with (data_dir / "structure-by-edge-count.csv").open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            if row["feature"] == "bipartite":
                groups[int(row["n"]), int(row["m"]), row["heuristic"]][row["present"]] = row
    points = []
    for (n, m, name), rows in sorted(groups.items()):
        if len(rows) != 2 or min(int(row["graphs"]) for row in rows.values()) < 5:
            continue
        stage = "first" if name == "h1" else "gnn"
        for present, row in rows.items():
            trials = int(row[f"{stage}_trials"])
            misses = int(row[f"{stage}_misses"])
            points.append({"n": n, "m": m, "heuristic": name, "bipartite": present == "True",
                           "graphs": int(row["graphs"]), "miss_rate": misses / trials})
    return points


def case_data(case):
    graph = decode_graph6(case["graph6"])
    model = frozen_model()
    scores = score_vertices(graph, model)
    features = node_features(graph, model.neighbor_rounds)
    order = sorted(range(graph.num_vertices), key=lambda v: (scores[v], v))
    removed = []
    gnn_cover = cover_from_scores(graph, scores, removal_order=removed)
    trials = [trial for trial in case["trials"] if trial["heuristic"] == "h2"]
    if any(trial["gnn_removal_order"] != removed for trial in trials):
        raise ValueError(f"{CASE_ID} score trace changed")
    critical_vertex = trials[0]["gnn_first_incompatible_choice"]["vertex"]
    later_scores = scores.copy()
    later_scores[critical_vertex] = max(scores) + 1
    later_cover = cover_from_scores(graph, later_scores)
    # Record which earlier removals forced each skipped vertex to stay.
    removed_so_far = set()
    ranked = []
    for vertex in order:
        blocked_by = sorted(graph.neighbors(vertex) & removed_so_far)
        ranked.append({"vertex": vertex, "degree": graph.degree(vertex), "score": scores[vertex],
                       "features": features[vertex], "blocked_by": blocked_by})
        if not blocked_by:
            removed_so_far.add(vertex)
    return {
        "graph6": case["graph6"], "graph_id": CASE_ID, "edges": case["edges"],
        "optimal_cover": case["optimum"]["vertices"], "gnn_cover": gnn_cover,
        "critical_vertex": critical_vertex, "critical_vertex_ranked_last_cover": later_cover,
        "gnn_removal_order": removed, "ranked": ranked,
        "final_trials": [{key: trial[key] for key in ("seed", "attempts", "size", "vertices")}
                         for trial in trials],
        "candidate_size_counts": Counter(size for trial in trials for size in trial["attempt_sizes"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=SWAP_RUNS)
    data_dir = parser.parse_args().input_dir
    boxes, coverage, example = attempt_data(data_dir)
    data = {"boxes": boxes, "gnn_first_pass": coverage, "density": density_data(data_dir),
            "case": case_data(example)}
    (data_dir / "follow-up.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
