"""Minimum Vertex Cover — improved exact solver."""

# STUDENT IMPLEMENTATION FILE — Checkpoint 2
# Keep the required solve() signature and return structure.

from argparse import Namespace
from time import perf_counter

from course.common.graph import Graph


def solve(instance: Graph, args: Namespace) -> tuple[dict, dict]:
    """Return an optimal cover using a selective exact-search strategy."""
    start_time = perf_counter()

    # TODO: Implement the improved exact algorithm.
    # Unlike Checkpoint 1, this solver should use information from partial
    # solutions/subproblems to avoid substantial complete-candidate work.
    # MVC supports a natural branch on an uncovered edge {u,v}: every cover
    # must contain u or v. Bounds, reductions, and improved branching may be
    # added as long as the method remains exact.
    bestCover = float("inf")
    best_vertices: list[int] = []

    searches = 0 #Number of search calls required to find the solution

    def search(vertices: list[int], edges): # Verts in cover, edges not covered.
        nonlocal bestCover, best_vertices, searches
        searches += 1

        if len(vertices) >= bestCover:
            return
        
        if len(edges) == 0:
            bestCover = len(vertices)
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

        return cur_cover






    search([], tuple(instance.edges))
    vertices = best_vertices

    solution = {
        "size": len(vertices),
        "vertices": vertices,
    }

    statistics = {
        "time": perf_counter() - start_time,
        "searches" : searches
        # Add one or more clearly defined work counters useful for your report.
    }

    return solution, statistics
