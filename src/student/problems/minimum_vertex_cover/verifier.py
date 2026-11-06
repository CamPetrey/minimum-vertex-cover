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
    if len(vertices) > k: # If candidate solution greater than k it is invalid
        return False

    vertex_set = set(vertices) # O(1) look ups

    for vertex in vertex_set: # Check that vertices in certificate are valid
        if vertex > graph.num_vertices - 1 or vertex < 0:
            return False 
        
    for edge in graph.edges: # Verify all edges are included in cover
        if edge[0] not in vertex_set and edge[1] not in vertex_set:
            return False

    return True
