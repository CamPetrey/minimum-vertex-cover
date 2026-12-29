"""Compare MVC heuristics on random graphs. Run from the repo root with PYTHONPATH=src."""

import csv
import json
from argparse import Namespace
from itertools import combinations
from pathlib import Path
from random import Random
from statistics import mean

from course.common.graph import Graph
from mvc.algorithms import heuristic1, heuristic2, improved
from mvc.gnn.training import exact_targets
from mvc.gnn.weights import FROZEN_WEIGHTS, frozen_model
from mvc.algorithms.verifier import is_vertex_cover


SIZES = (10, 15, 20, 30, 60, 120, 240, 480, 960)
GRAPHS_PER_SIZE = 24
EXPECTED_DEGREE = 4
BLOCK_SIZE = 30
TIME_BUDGET_SECONDS = 0.1
OUTPUT = Path(__file__).resolve().parent
HEURISTICS = (("degree", heuristic1.solve), ("gnn", heuristic2.solve))


def random_graph(size: int, seed: int, *, expected_degree: int = EXPECTED_DEGREE) -> tuple[Graph, int]:
    rng = Random(seed)
    vertices = list(range(size))
    rng.shuffle(vertices)
    blocks = [vertices[offset:offset + BLOCK_SIZE] for offset in range(0, size, BLOCK_SIZE)]
    block_for = {vertex: index for index, block in enumerate(blocks) for vertex in block}
    joined = len(blocks) > 1
    edges = set()
    cover = []
    for block in blocks:
        probability = min(1.0, (expected_degree - int(joined)) / max(1, len(block) - 1))
        block_edges = [(u, v) for u, v in combinations(range(len(block)), 2) if rng.random() < probability]
        graph = Graph.from_edges(len(block), block_edges)
        optimum, _ = exact_targets(graph)
        witness, _ = improved.solve(graph, Namespace())
        if witness['size'] != optimum or not is_vertex_cover(graph, witness['vertices'], optimum):
            raise ValueError(f"Could not certify block optimum for size {size}, seed {seed}")
        cover.extend(block[vertex] for vertex in witness['vertices'])
        edges.update(tuple(sorted((block[u], block[v]))) for u, v in block_edges)

    # Every cover needs at least the sum of the block optima. Preserve a
    # cover of that size by adding only cross edges that touch its vertices.
    if joined and cover:
        target_edges = len(edges) + size // 2
        while len(edges) < target_edges:
            u, v = rng.choice(cover), rng.choice(vertices)
            if block_for[u] != block_for[v]:
                edges.add(tuple(sorted((u, v))))
    graph = Graph.from_edges(size, sorted(edges))
    if not is_vertex_cover(graph, cover, len(cover)):
        raise ValueError(f"Invalid optimum witness for size {size}, seed {seed}")
    return graph, len(cover)


def measure(size: int, seed: int) -> dict:
    graph, optimum = random_graph(size, seed)
    row = {
        "vertices": size,
        "edges": len(graph.edges),
        "blocks": (size + BLOCK_SIZE - 1) // BLOCK_SIZE,
        "seed": seed,
        "optimum": optimum,
        "budget_seconds": TIME_BUDGET_SECONDS,
    }
    for name, solve in HEURISTICS:
        result, stats = solve(graph, Namespace(seed=seed, time_budget=TIME_BUDGET_SECONDS))
        cover_size = result["size"]
        if cover_size < optimum or not is_vertex_cover(graph, result["vertices"], cover_size):
            raise ValueError(f"Size {size}, seed {seed}, {name}: invalid cover")
        if stats["attempts"] < 1:
            raise RuntimeError(f"Size {size}, seed {seed}, {name}: no completed attempt")

        extra_vertices = cover_size - optimum
        row[f"{name}_cover_size"] = cover_size
        row[f"{name}_extra_vertices"] = extra_vertices
        row[f"{name}_gap_percent"] = 100 * extra_vertices / optimum if optimum else 0.0
        row[f"{name}_attempts"] = stats["attempts"]
        if name == "gnn":
            first_size = stats["gnn_first_size"]
            if graph.edges and first_size is None:
                raise RuntimeError(f"Size {size}, seed {seed}: GNN scoring did not finish")
            row["gnn_first_cover_size"] = first_size
    return row


def main() -> None:
    training = json.loads(FROZEN_WEIGHTS.read_text(encoding="utf-8"))["training"]
    frozen_model()  # Load weights before timing inference.
    trials = []
    summary = []
    for size in SIZES:
        group = [measure(size, 600_000 + 100 * size + index) for index in range(GRAPHS_PER_SIZE)]
        trials.extend(group)
        point = {
            "vertices": size,
            **{
                f"{name}_mean_{metric}": mean(row[f"{name}_{metric}"] for row in group)
                for name, _ in HEURISTICS
                for metric in ("gap_percent", "extra_vertices")
            },
        }
        summary.append(point)
        print(
            f"n={size}: randomized degree {point['degree_mean_gap_percent']:.3f}%, "
            f"GNN-assisted {point['gnn_mean_gap_percent']:.3f}%",
            flush=True,
        )

    with (OUTPUT / "size-sweep.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(trials[0]))
        writer.writeheader()
        writer.writerows(trials)
    data = {
        "max_training_vertices": training["max_training_vertices"],
        "graphs_per_size": GRAPHS_PER_SIZE,
        "expected_degree": EXPECTED_DEGREE,
        "max_block_vertices": BLOCK_SIZE,
        "budget_seconds": TIME_BUDGET_SECONDS,
        "points": summary,
    }
    (OUTPUT / "size-summary.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
