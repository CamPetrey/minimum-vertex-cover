"""One round of neighbor aggregation followed by a small neural network."""

from collections.abc import Sequence
from math import fsum, log1p, tanh

from course.common.graph import Graph

# Each hidden unit has a weight for the vertex, a weight for its neighbors,
# a hidden bias, and a weight connecting the unit to the output.
HiddenUnit = tuple[float, float, float, float]


def node_features(graph: Graph) -> list[tuple[float, float]]:
    """Pair each vertex's log(1 + degree) with the mean of its neighbors' values."""
    log_degrees = []
    for vertex in range(graph.num_vertices):
        degree = graph.degree(vertex)
        log_degrees.append(log1p(degree))

    features = []
    for vertex in range(graph.num_vertices):
        log_degree = log_degrees[vertex]
        # Get the degree values that this vertex receives from its neighbors.
        neighbor_values = []
        for neighbor in graph.neighbors(vertex):
            neighbor_values.append(log_degrees[neighbor])

        neighbor_mean = 0.0
        if neighbor_values:
            neighbor_mean = fsum(neighbor_values) / len(neighbor_values)

        features.append((log_degree, neighbor_mean))

    return features


def forward(
    log_degree: float,
    neighbor_mean: float,
    units: Sequence[HiddenUnit],
    output_bias: float,
) -> tuple[list[float], float]:
    """Apply the shared hidden units and return activations and the vertex score."""
    hidden = []
    output_values = []
    for self_weight, neighbor_weight, bias, output_weight in units:
        vertex_part = self_weight * log_degree
        neighbor_part = neighbor_weight * neighbor_mean
        # Use tanh so the score can learn more than a single weighted sum.
        activation = tanh(vertex_part + neighbor_part + bias)
        hidden.append(activation)
        output_values.append(output_weight * activation)

    score = output_bias + sum(output_values)
    return hidden, score


def score_vertices(
    graph: Graph, units: Sequence[HiddenUnit], output_bias: float
) -> list[float]:
    """Run the same network on all vertices and return scores in vertex order."""
    scores = []
    for log_degree, neighbor_mean in node_features(graph):
        _, score = forward(log_degree, neighbor_mean, units, output_bias)
        scores.append(score)

    return scores


def cover_from_scores(graph: Graph, scores: Sequence[float]) -> list[int]:
    """Remove low-scoring vertices whenever every neighbor stays in the cover."""
    in_cover = [True] * graph.num_vertices
    ranked_vertices = []
    for vertex in range(graph.num_vertices):
        ranked_vertices.append((scores[vertex], vertex))
    # Sort by score first and use the vertex ID to break ties.
    ranked_vertices.sort()

    for _, vertex in ranked_vertices:
        can_remove = True
        for neighbor in graph.neighbors(vertex):
            # If this neighbor is already out, the vertex has to cover their edge.
            if not in_cover[neighbor]:
                can_remove = False
                break
        if can_remove:
            in_cover[vertex] = False

    cover = []
    for vertex in range(graph.num_vertices):
        if in_cover[vertex]:
            cover.append(vertex)

    return cover
