"""Evaluate the generated MVC suites with reproducible construction limits."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from course.common.graph6 import decode_graph6
from mvc.algorithms import exhaustive, heuristic1, heuristic2
from mvc.gnn.weights import FROZEN_WEIGHTS
from mvc.algorithms.verifier import is_vertex_cover

EXPECTED_GRAPHS = {6: 156, 7: 1044, 8: 12346}
SUITES = ROOT / "benchmarks/minimum_vertex_cover/external/geng"
SWAP_RUNS = ROOT / "experiments/local/mvc_geng/score-swaps"
SEEDS = (11, 29, 47)
TIME_LIMIT = 5.0


def check_cover(graph, vertices, size, minimum=0):
    if len(vertices) != size or len(set(vertices)) != size or size < minimum:
        raise ValueError(f"Inconsistent cover size {size} for {vertices}, minimum {minimum}")
    if not is_vertex_cover(graph, vertices, size):
        raise ValueError(f"Invalid cover {vertices} for {graph.edges}")


def evaluate(instance, *, attempt_limit):
    graph_id, path = instance
    graph6 = path.read_text(encoding="ascii").strip()
    graph = decode_graph6(graph6)
    exact, _ = exhaustive.solve(graph, argparse.Namespace())
    optimum = exact["size"]
    check_cover(graph, exact["vertices"], optimum)
    trials = []
    vertices = set(range(graph.num_vertices))
    for seed in SEEDS:
        args = argparse.Namespace(seed=seed, time_budget=TIME_LIMIT)
        h1, h1_stats = heuristic1.solve(
            graph, args, attempt_limit, record_choices=True, profile_attempts=True
        )
        h2, h2_stats = heuristic2.solve(
            graph, args, max_attempts=attempt_limit, record_choices=True, profile_attempts=True
        )
        for name, solution, stats in (("h1", h1, h1_stats), ("h2", h2, h2_stats)):
            # A deadline hit would invalidate the construction-limited comparison.
            if stats["time"] >= TIME_LIMIT:
                raise RuntimeError(f"{graph_id} {name} seed {seed} reached the time limit")
            check_cover(graph, solution["vertices"], solution["size"], optimum)
            sizes = stats["attempt_sizes"]
            minimum_attempts = attempt_limit if name == "h1" else 1
            if name == "h2" and graph.edges:
                minimum_attempts = 2
            if (
                len(sizes) != stats["attempts"]
                or not minimum_attempts <= len(sizes) <= attempt_limit
                or sizes[0] != stats["first_size"] or min(sizes) != solution["size"]
                or max(sizes) > graph.num_vertices
            ):
                raise ValueError(f"{graph_id} {name} seed {seed} has inconsistent sizes {sizes}")
            trials.append({"heuristic": name, "seed": seed, **solution, **stats})
        check_cover(graph, h1_stats["first_choices"], h1_stats["first_size"], optimum)
        degree_cover = sorted(vertices.difference(h2_stats["degree_removal_order"]))
        check_cover(graph, degree_cover, h2_stats["first_size"], optimum)
        if h2_stats["gnn_first_size"] is not None:
            gnn_cover = sorted(vertices.difference(h2_stats["gnn_removal_order"]))
            check_cover(graph, gnn_cover, h2_stats["gnn_first_size"], optimum)
            if h2_stats["attempt_sizes"][1] != h2_stats["gnn_first_size"]:
                raise ValueError(f"{graph_id} seed {seed} has an inconsistent GNN size")
    return {"graph_id": graph_id, "n": graph.num_vertices, "graph6": graph6,
            "edges": graph.edges, "optimum": exact, "trials": trials}


def run_suite(pool, size, attempt_limit, output_dir):
    suite = f"mvc_geng_n{size}"
    manifest_path = SUITES / suite / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest["suites"][suite]
    count = EXPECTED_GRAPHS[size]
    if not manifest["exhaustive_generation"] or len(entries) != count:
        raise ValueError(f"Expected a complete suite of {count} graphs for n={size}")
    instances = [(entry["id"], manifest_path.parent / entry["file"]) for entry in entries]
    metadata = {
        "geng_command": manifest["geng_command"], "graph_count": count, "seeds": SEEDS,
        "attempt_limit": attempt_limit, "time_limit_seconds": TIME_LIMIT,
        "profile_attempts": True, "h2_retry_policy": "score_swaps",
        "python": sys.version.split()[0],
        "weights_sha256": sha256(FROZEN_WEIGHTS.read_bytes()).hexdigest(),
    }
    output = output_dir / f"n{size}.jsonl"
    temporary = output.with_suffix(".tmp")
    print(f"n={size}: evaluating {count:,} graphs", flush=True)
    with temporary.open("w", encoding="utf-8") as file:
        file.write(json.dumps({"settings": metadata}) + "\n")
        rows = pool.map(partial(evaluate, attempt_limit=attempt_limit), instances, chunksize=32)
        for index, row in enumerate(rows, start=1):
            if row["n"] != size:
                raise ValueError(f"Wrong graph size for {row['graph_id']}")
            file.write(json.dumps(row, separators=(",", ":")) + "\n")
            if index % 1000 == 0 or index == count:
                print(f"n={size}: {index:,}/{count:,} verified", flush=True)
    temporary.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, choices=EXPECTED_GRAPHS, default=(6, 7, 8))
    parser.add_argument("--attempts", type=int, default=32)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--output-dir", type=Path, default=SWAP_RUNS)
    args = parser.parse_args()
    if args.attempts < 2 or args.jobs < 1:
        parser.error("use at least two attempts (degree and GNN for H2) and one worker")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for size in args.sizes:
            run_suite(pool, size, args.attempts, args.output_dir)


if __name__ == "__main__":
    main()
