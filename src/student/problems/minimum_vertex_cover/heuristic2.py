"""Minimum Vertex Cover — second heuristic solver."""

# STUDENT IMPLEMENTATION FILE — Final Project for three-person teams
# Keep the required solve() signature and return structure.

from argparse import Namespace
from time import perf_counter

from course.common.graph import Graph
from .gnn import cover_from_scores, score_vertices
from .gnn_weights import HIDDEN_UNITS, OUTPUT_BIAS


def solve(instance: Graph, args: Namespace) -> tuple[dict, dict]:
    """Return a solution dictionary and a statistics dictionary."""
    start_time = perf_counter()

    # TODO: Implement the second heuristic algorithm.
    vertices: list[int] = []

    # Score each vertex, then remove low-scoring vertices when it is safe.
    scores = score_vertices(instance, HIDDEN_UNITS, OUTPUT_BIAS)
    cover = cover_from_scores(instance, scores)
    vertices.extend(cover)

    solution = {
        "size": len(vertices),
        "vertices": vertices,
    }

    statistics = {
        "time": perf_counter() - start_time,
    }

    return solution, statistics
