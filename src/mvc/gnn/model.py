from collections.abc import Sequence
from dataclasses import dataclass
from math import fsum, log1p, tanh
from operator import mul
from random import Random
from time import perf_counter

from course.common.graph import Graph


@dataclass
class Unit:
    weights: list[float]
    bias: float = 0.0

    def __call__(self, inputs: Sequence[float]) -> float:
        return sum(map(mul, self.weights, inputs)) + self.bias


@dataclass
class Model:
    layers: list[list[Unit]]
    neighbor_rounds: int

    @property
    def parameter_count(self) -> int:
        return sum(len(unit.weights) + 1 for layer in self.layers for unit in layer)


def initialize_model(width: int = 6, hidden_layers: int = 1, neighbor_rounds: int = 1,
                     *, seed: int = 413) -> Model:
    """Initialize a network with one output score and a shared hidden width."""
    rng = Random(seed)
    sizes = [1 + neighbor_rounds, *([width] * hidden_layers), 1]
    layers = [
        [Unit([rng.uniform(-0.5, 0.5) for _ in range(inputs)]) for _ in range(outputs)]
        for inputs, outputs in zip(sizes, sizes[1:])
    ]
    return Model(layers, neighbor_rounds)


def node_features(graph: Graph, neighbor_rounds: int = 1,
                  *, deadline: float | None = None) -> list[tuple[float, ...]]:
    """Use log degree and successive means over neighbors as input features."""
    values = [log1p(graph.degree(vertex)) for vertex in range(graph.num_vertices)]
    columns = [values]
    for _ in range(neighbor_rounds):
        means = []
        for vertex in range(graph.num_vertices):
            if deadline is not None and perf_counter() >= deadline:
                raise TimeoutError
            neighbors = graph.neighbors(vertex)
            means.append(fsum(values[neighbor] for neighbor in neighbors) / len(neighbors)
                         if neighbors else 0.0)
        values = means
        columns.append(values)
    return list(zip(*columns))


def forward(model: Model, features: tuple[float, ...]) -> tuple[list[Sequence[float]], float]:
    """Return layer inputs for training and the vertex's final score."""
    activations: list[Sequence[float]] = [features]
    for layer in model.layers[:-1]:
        inputs = activations[-1]
        activations.append([tanh(unit(inputs)) for unit in layer])
    return activations, model.layers[-1][0](activations[-1])


def score_vertices(
    graph: Graph,
    model: Model,
    *,
    deadline: float | None = None,
) -> list[float]:
    """Run the same network on all vertices and return scores in vertex order."""
    scores = []
    score_by_features: dict[tuple[float, ...], float] = {}
    for features in node_features(graph, model.neighbor_rounds, deadline=deadline):
        if deadline is not None and perf_counter() >= deadline:
            raise TimeoutError
        score = score_by_features.get(features)
        if score is None:
            _, score = forward(model, features)
            score_by_features[features] = score
        scores.append(score)

    return scores


def cover_from_scores(
    graph: Graph, scores: Sequence[float], *, deadline: float | None = None,
    removal_order: list[int] | None = None,
) -> list[int]:
    """Remove low-scoring vertices whenever every neighbor stays in the cover."""
    in_cover = [True] * graph.num_vertices
    ranked_vertices = []
    for vertex in range(graph.num_vertices):
        ranked_vertices.append((scores[vertex], vertex))
    # Sort by score first and use the vertex ID to break ties.
    ranked_vertices.sort()

    for _, vertex in ranked_vertices:
        if deadline is not None and perf_counter() >= deadline:
            raise TimeoutError
        can_remove = True
        for neighbor in graph.neighbors(vertex):
            # If this neighbor is already out, the vertex has to cover their edge.
            if not in_cover[neighbor]:
                can_remove = False
                break
        if can_remove:
            in_cover[vertex] = False
            if removal_order is not None:
                removal_order.append(vertex)

    cover = []
    for vertex in range(graph.num_vertices):
        if in_cover[vertex]:
            cover.append(vertex)

    return cover
