"""Minimum Vertex Cover — improved exact solver."""

# STUDENT IMPLEMENTATION FILE — Checkpoint 2
# Keep the required solve() signature and return structure.

from argparse import Namespace
from time import perf_counter

from course.common.graph import Graph
from .bound import lower_bound


def solve(instance: Graph, args: Namespace) -> tuple[dict, dict]:
    """Return an optimal cover using a selective exact-search strategy."""
    start_time = perf_counter()

    # TODO: Implement the improved exact algorithm.
    # Unlike Checkpoint 1, this solver should use information from partial
    # solutions/subproblems to avoid substantial complete-candidate work.
    # MVC supports a natural branch on an uncovered edge {u,v}: every cover
    # must contain u or v. Bounds, reductions, and improved branching may be
    # added as long as the method remains exact.

    best_vertices: list[int] = []

    # Start with a valid greedy cover so bounds can prune immediately.
    def get_degree(current):
        return degrees[current]

    greedy_edges = list(instance.edges)
    while greedy_edges:
        degrees = [0] * instance.num_vertices
        for left, right in greedy_edges:
            degrees[left] += 1
            degrees[right] += 1
        vertex = max(range(instance.num_vertices), key=get_degree)
        best_vertices.append(vertex)
        remaining_edges = []
        for left, right in greedy_edges:
            if left != vertex and right != vertex:
                remaining_edges.append((left, right))
        greedy_edges = remaining_edges
    bestCover = len(best_vertices)

    searches = 0  # Number of search calls required to find the solution

    def search(vertices: list[int], edges):  # Verts in cover, edges not covered.
        nonlocal bestCover, best_vertices, searches
        searches += 1

        if len(vertices) >= bestCover:
            return

        if len(edges) == 0:
            bestCover = len(vertices)
            best_vertices = vertices
            return

        remaining_graph = Graph.from_edges(instance.num_vertices, edges)
        if len(vertices) + lower_bound(remaining_graph) >= bestCover:
            return

        # A leaf's neighbor can always be chosen in an optimal remaining cover.
        for vert in range(remaining_graph.num_vertices):
            if remaining_graph.degree(vert) == 1:
                vertex = list(remaining_graph.neighbors(vert))[0]
                remaining_edges = []
                for left, right in edges:
                    if left != vertex and right != vertex:
                        remaining_edges.append((left, right))
                search(vertices + [vertex], remaining_edges)
                return

        u, v = edges[0]
        for vertex in (u, v):
            cur_cover = vertices + [vertex]
            remaining_edges = []

            for left, right in edges:
                if left != vertex and right != vertex:
                    remaining_edges.append((left, right))

            search(cur_cover, remaining_edges)

        return

    search([], tuple(instance.edges))
    vertices = best_vertices

    solution = {
        "size": len(vertices),
        "vertices": vertices,
    }

    statistics = {
        "time": perf_counter() - start_time,
        "searches": searches,
        # Add one or more clearly defined work counters useful for your report.
    }

    return solution, statistics
