"""Early branch-and-bound baseline for minimum vertex cover."""

# STUDENT IMPLEMENTATION FILE — Checkpoint 2
# Keep the required solve() signature and return structure.

from argparse import Namespace
from time import perf_counter

from course.common.graph import Graph


def solve(instance: Graph, args: Namespace) -> tuple[dict, dict]:
    """Return an optimal cover using a selective exact-search strategy."""
    start_time = perf_counter()

    best_size = float("inf")
    best_vertices: list[int] = []

    searches = 0

    def search(vertices: list[int], edges):
        nonlocal best_size, best_vertices, searches
        searches += 1

        if len(vertices) >= best_size:
            return

        if not edges:
            best_size = len(vertices)
            best_vertices = vertices
            return

        u, v = edges[0]
        for vertex in (u, v):
            cur_cover = vertices + [vertex]
            remaining_edges = []

            for left, right in edges:
                if left != vertex and right != vertex:
                    remaining_edges.append((left, right))

            search(cur_cover, remaining_edges)

    search([], tuple(instance.edges))
    vertices = best_vertices

    solution = {
        "size": len(vertices),
        "vertices": vertices,
    }

    statistics = {"time": perf_counter() - start_time, "searches": searches}

    return solution, statistics
