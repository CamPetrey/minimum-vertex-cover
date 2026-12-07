"""Minimum Vertex Cover — improved exact solver."""

# STUDENT IMPLEMENTATION FILE — Checkpoint 2
# Keep the required solve() signature and return structure.

from argparse import Namespace
from time import perf_counter

from course.common.graph import Graph
from .bound import lower_bound


def _clique_bound(graph: Graph, active_vertices: set[int], cutoff: int) -> int:
    """Pack disjoint cliques and count the cover vertices they require."""
    unused = active_vertices.copy()
    bound = 0
    while unused and bound < cutoff:
        vertex = unused.pop()
        candidates = unused.intersection(graph.neighbors(vertex))
        while candidates and bound < cutoff:
            neighbor = candidates.pop()
            unused.remove(neighbor)
            bound += 1
            candidates.intersection_update(graph.neighbors(neighbor))
    return bound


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
    clique_prunes = 0
    matching_calls = 0

    def search(vertices: list[int], edges):  # Verts in cover, edges not covered.
        nonlocal bestCover, best_vertices, searches, clique_prunes, matching_calls
        searches += 1

        if len(vertices) >= bestCover:
            return

        if len(edges) == 0:
            bestCover = len(vertices)
            best_vertices = vertices
            return

        remaining_graph = Graph.from_edges(instance.num_vertices, edges)
        needed = bestCover - len(vertices)
        active_vertices = {vertex for edge in edges for vertex in edge}
        if _clique_bound(remaining_graph, active_vertices, needed) >= needed:
            clique_prunes += 1
            return

        # Each matching edge consumes two distinct active vertices.
        if needed <= len(active_vertices) // 2:
            matching_calls += 1
            if lower_bound(remaining_graph) >= needed:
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

        vertex = max(active_vertices, key=remaining_graph.degree)
        # A cover either includes this vertex or includes all of its neighbors.
        remaining_edges = [edge for edge in edges if vertex not in edge]
        search(vertices + [vertex], remaining_edges)

        neighbors = remaining_graph.neighbors(vertex)
        if len(vertices) + len(neighbors) < bestCover:
            remaining_edges = [edge for edge in edges if neighbors.isdisjoint(edge)]
            search(vertices + sorted(neighbors), remaining_edges)

    search([], tuple(instance.edges))
    vertices = best_vertices

    solution = {
        "size": len(vertices),
        "vertices": vertices,
    }

    statistics = {
        "time": perf_counter() - start_time,
        "searches": searches,
        "clique_prunes": clique_prunes,
        "matching_calls": matching_calls,
    }

    return solution, statistics
