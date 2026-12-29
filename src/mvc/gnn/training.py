"""Train the vertex scoring network on progressively larger graphs."""

from collections.abc import Callable
from copy import deepcopy
from functools import cache
from itertools import combinations, count
from math import exp, tanh
from random import Random
from time import perf_counter

from course.common.graph import Graph

from .model import (
    Model,
    cover_from_scores,
    forward,
    initialize_model,
    node_features,
    score_vertices,
)

EVALUATION_BANDS = ((7, 9), (10, 12), (13, 15))
GRAPHS_PER_STAGE = 160
VALIDATION_GRAPHS_PER_BAND = 30
DEFAULT_TRAINING_BUDGET = 6.0
LABEL_TIME_BUDGET = 0.05
TrainingExample = tuple[tuple[float, ...], float]


def synthetic_graphs(
    count: int, min_vertices: int, max_vertices: int, *, seed: int = 412,
    deadline: float = float("inf"),
) -> list[Graph]:
    """Generate distinct labeled graphs from three small-graph families."""
    rng = Random(seed)
    graphs = []
    seen = set()
    while len(graphs) < count and perf_counter() < deadline:
        n = rng.randint(min_vertices, max_vertices)
        vertices = list(range(n))
        rng.shuffle(vertices)
        # Cycle through the three families so each split has the same mix.
        family = len(graphs) % 3
        edges = []
        if family == 0:
            # Each new vertex attaches to one earlier vertex, forming a tree.
            for i in range(1, n):
                parent = rng.choice(vertices[:i])
                edges.append((vertices[i], parent))
        elif family == 1:
            split = rng.randint(2, n - 2)
            left = vertices[:split]
            right = vertices[split:]
            density = rng.uniform(0.2, 0.9)
            for u in left:
                for v in right:
                    if rng.random() < density:
                        edges.append((u, v))
        else:
            density = rng.uniform(0.1, 0.8)
            for u, v in combinations(vertices, 2):
                if rng.random() < density:
                    edges.append((u, v))

        graph = Graph.from_edges(n, edges)
        key = (n, graph.edges)
        if key not in seen:
            seen.add(key)
            graphs.append(graph)
    return graphs


def exact_targets(graph: Graph, *, deadline: float = float("inf")) -> tuple[int, list[float]]:
    """Return the optimum size and each vertex's frequency in optimum covers."""
    n = graph.num_vertices
    adjacency = [sum(1 << neighbor for neighbor in graph.neighbors(v)) for v in range(n)]

    @cache
    def independent_sets(remaining: int) -> tuple[int, int, tuple[int, ...]]:
        if perf_counter() >= deadline:
            raise TimeoutError("Exact labeling exceeded its deadline")

        # Independent-set sizes add across components, and their counts multiply.
        component = remaining & -remaining
        frontier = component
        while frontier:
            vertex_bit = frontier & -frontier
            frontier ^= vertex_bit
            neighbors = adjacency[vertex_bit.bit_length() - 1] & remaining & ~component
            component |= neighbors
            frontier |= neighbors
        if component != remaining:
            left_size, left_count, left_hits = independent_sets(component)
            right_size, right_count, right_hits = independent_sets(remaining ^ component)
            hits = tuple(left * right_count + right * left_count
                         for left, right in zip(left_hits, right_hits))
            return left_size + right_size, left_count * right_count, hits

        if remaining.bit_count() <= 1:
            return remaining.bit_count(), 1, tuple(int(bool(remaining & (1 << v))) for v in range(n))

        vertex = max(
            (v for v in range(n) if remaining & (1 << v)),
            key=lambda v: (adjacency[v] & remaining).bit_count(),
        )
        without_vertex = remaining ^ (1 << vertex)
        excluded_size, excluded_count, excluded_hits = independent_sets(without_vertex)
        included_size, included_count, included_hits = independent_sets(without_vertex & ~adjacency[vertex])
        included_size += 1
        if excluded_size > included_size:
            return excluded_size, excluded_count, excluded_hits

        hits = list(included_hits)
        hits[vertex] = included_count
        if included_size > excluded_size:
            return included_size, included_count, tuple(hits)
        return included_size, included_count + excluded_count, tuple(
            included + excluded for included, excluded in zip(hits, excluded_hits)
        )

    try:
        size, num_optima, hits = independent_sets((1 << n) - 1)
    finally:
        independent_sets.cache_clear()
    # A minimum cover is the complement of a maximum independent set.
    return n - size, [(num_optima - hit) / num_optima for hit in hits]


def _sigmoid(score: float) -> float:
    value = exp(-abs(score))
    return 1 / (1 + value) if score >= 0 else value / (1 + value)


def _train_shallow(model: Model, features: tuple[float, ...], target: float,
                   learning_rate: float) -> None:
    """Use scalar backpropagation for the common single-hidden-layer case."""
    hidden, (output,) = model.layers
    activations = [tanh(unit(features)) for unit in hidden]
    output_step = learning_rate * (_sigmoid(output(activations)) - target)
    output.bias -= output_step
    for index, (unit, activation) in enumerate(zip(hidden, activations)):
        step = output_step * output.weights[index] * (1 - activation ** 2)
        for i, value in enumerate(features):
            unit.weights[i] -= step * value
        unit.bias -= step
        output.weights[index] -= output_step * activation


def _train_deep(model: Model, features: tuple[float, ...], target: float,
                learning_rate: float) -> None:
    activations, score = forward(model, features)
    deltas = [_sigmoid(score) - target]
    for layer_index in reversed(range(len(model.layers))):
        layer = model.layers[layer_index]
        inputs = activations[layer_index]
        # Pass the error back through the old weights before updating them.
        previous_deltas = []
        if layer_index:
            previous_deltas = [
                (1 - activation ** 2) * sum(
                    delta * unit.weights[i] for delta, unit in zip(deltas, layer)
                )
                for i, activation in enumerate(inputs)
            ]
        for delta, unit in zip(deltas, layer):
            step = learning_rate * delta
            for i, activation in enumerate(inputs):
                unit.weights[i] -= step * activation
            unit.bias -= step
        deltas = previous_deltas


def train(
    examples: list[TrainingExample],
    *,
    initial_model: Model | None = None,
    epochs: int = 40,
    start_epoch: int = 0,
    seed: int = 413,
    deadline: float = float("inf"),
) -> Model | None:
    """Train one stage, leaving the previous model intact if time runs out."""
    rng = Random(seed)
    model = initialize_model(seed=seed) if initial_model is None else deepcopy(initial_model)
    train_example = _train_shallow if len(model.layers) == 2 else _train_deep
    examples = examples.copy()
    for _ in range(start_epoch):
        rng.shuffle(examples)
    for epoch in range(start_epoch, start_epoch + epochs):
        if perf_counter() >= deadline:
            return None
        rng.shuffle(examples)
        learning_rate = 0.03 / (1 + epoch / 10)
        for index, (features, target) in enumerate(examples):
            if index % 256 == 0 and perf_counter() >= deadline:
                return None
            train_example(model, features, target, learning_rate)
    return model


def train_curriculum(
    deadline: float,
    *,
    initial_model: Model | None = None,
    validation_graphs: list[Graph] | None = None,
    on_stage: Callable[[Model, dict[str, int]], None] | None = None,
) -> tuple[Model | None, dict[str, int]]:
    """Keep training on larger size bands until the deadline."""
    progress = {
        "training_stages": 0,
        "training_graphs": 0,
        "training_max_vertices": 0,
        "selected_stage": 0,
        "selected_max_vertices": 0,
    }
    if perf_counter() >= deadline:
        return None, progress

    if validation_graphs is None:
        validation_graphs = []
        for low, high in EVALUATION_BANDS:
            graphs = synthetic_graphs(GRAPHS_PER_STAGE + VALIDATION_GRAPHS_PER_BAND,
                                      low, high, deadline=deadline)
            validation_graphs.extend(graphs[GRAPHS_PER_STAGE:])

    model = initial_model
    best_model = None
    best_total = float("inf")
    for low in count(7, 3):
        if perf_counter() >= deadline:
            break
        batch = synthetic_graphs(GRAPHS_PER_STAGE, low, low + 2, deadline=deadline)
        examples = []
        labeled_sizes = []
        for graph in batch:
            now = perf_counter()
            if now >= deadline:
                break
            # Move on from hard examples so one graph cannot stall the curriculum.
            try:
                _, targets = exact_targets(graph, deadline=min(deadline, now + LABEL_TIME_BUDGET))
            except (TimeoutError, RecursionError):
                continue
            examples.extend(zip(node_features(graph), targets))
            labeled_sizes.append(graph.num_vertices)
        if not examples:
            continue

        model = train(examples, initial_model=model, deadline=deadline)
        if model is None:
            break

        try:
            total = sum(
                len(cover_from_scores(
                    graph, score_vertices(graph, model, deadline=deadline),
                    deadline=deadline,
                )) / max(1, graph.num_vertices)
                for graph in validation_graphs
            )
        except TimeoutError:
            break
        progress["training_stages"] += 1
        progress["training_graphs"] += len(labeled_sizes)
        progress["training_max_vertices"] = max(progress["training_max_vertices"], max(labeled_sizes))
        # Break ties in favor of the model that trained on more graph sizes.
        if total <= best_total:
            best_model = model
            best_total = total
            progress["selected_stage"] = progress["training_stages"]
            progress["selected_max_vertices"] = progress["training_max_vertices"]
        if on_stage is not None:
            on_stage(best_model, progress)

    return best_model, progress
