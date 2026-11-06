"""Polynomial-time certificate verifier for Minimum Vertex Cover.

STUDENT IMPLEMENTATION FILE — Checkpoint 1

The decision problem asks whether ``graph`` has a vertex cover of size at most
``k``.  ``vertices`` is the proposed certificate.
"""

from course.common.graph import Graph


def is_vertex_cover(graph: Graph, vertices: list[int], k: int) -> bool:
    """Return True exactly when ``vertices`` certifies a YES instance.

    Return True only when ``vertices`` is a valid vertex cover of ``graph``
    and the cover contains at most ``k`` vertices.
    """
    if len(vertices) > k:
        return False

    for edge in graph.edges:
        if edge[0] not in vertices and edge[1] not in vertices:
            return False

    return True
