"""Minimum Vertex Cover — first heuristic solver."""

# STUDENT IMPLEMENTATION FILE — Checkpoint 2
# Keep the required solve() signature and return structure.

from argparse import Namespace
import random
from time import perf_counter

from course.common.graph import Graph


def solve(instance: Graph, args: Namespace) -> tuple[dict, dict]:
    """Return a solution dictionary and a statistics dictionary."""
    start_time = perf_counter()

    rng = random.Random(getattr(args, "seed", None))
    edges = list(instance.edges)
    rng.shuffle(edges)

    vertices = []
    selected = set()
    for u, v in edges:
        if u in selected or v in selected:
            continue
        vertex = rng.choice((u, v))
        vertices.append(vertex)
        selected.add(vertex)

    solution = {
        "size": len(vertices),
        "vertices": vertices,
    }

    statistics = {
        "time": perf_counter() - start_time,
    }

    return solution, statistics
