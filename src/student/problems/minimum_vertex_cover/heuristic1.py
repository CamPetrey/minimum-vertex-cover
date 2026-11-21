"""Minimum Vertex Cover — first heuristic solver."""

# STUDENT IMPLEMENTATION FILE — Checkpoint 2
# Keep the required solve() signature and return structure.

from argparse import Namespace
import random
from time import perf_counter

from course.common.graph import Graph


def solve(instance: Graph, args: Namespace, attempts=16) -> tuple[dict, dict]:
    """Return a solution dictionary and a statistics dictionary."""
    start_time = perf_counter()
    if type(attempts) is not int or attempts < 1:
        raise ValueError("attempts must be a positive integer")
    rng = random.Random(getattr(args, "seed", None))

    best_vertices = None
    for _ in range(attempts):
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

        if best_vertices is None:
            first_size = len(vertices)
            best_vertices = vertices
        elif len(vertices) < len(best_vertices):
            best_vertices = vertices

    solution = {
        "size": len(best_vertices),
        "vertices": best_vertices,
    }

    statistics = {
        "time": perf_counter() - start_time,
        "attempts": attempts,
        "first_size": first_size,
    }

    return solution, statistics
