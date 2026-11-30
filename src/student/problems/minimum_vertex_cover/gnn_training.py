"""Train the vertex scoring network on small graphs."""

from itertools import combinations
from math import exp
from random import Random

from course.common.graph import Graph
from .gnn import HiddenUnit, forward, node_features
from .verifier import is_vertex_cover

NUM_TRAINING_GRAPHS = 480


def synthetic_graphs(count: int) -> list[Graph]:
    """Generate distinct labeled graphs from three small-graph families."""
    rng = Random(412)
    graphs = []
    seen = set()
    while len(graphs) < count:
        n = rng.randint(7, 12)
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


def exact_targets(graph: Graph) -> tuple[int, list[float]]:
    """Return the optimum size and each vertex's frequency in optimum covers."""
    for size in range(graph.num_vertices + 1):
        counts = [0] * graph.num_vertices
        num_optima = 0
        for subset in combinations(range(graph.num_vertices), size):
            vertices = list(subset)
            if is_vertex_cover(graph, vertices, size):
                num_optima += 1
                for vertex in vertices:
                    counts[vertex] += 1

        if num_optima > 0:
            targets = []
            for count in counts:
                targets.append(count / num_optima)
            return size, targets

    raise RuntimeError("The full vertex set should always be a cover")


def train(graphs: list[Graph]) -> tuple[list[HiddenUnit], float]:
    rng = Random(413)
    examples = []
    for graph in graphs:
        # Get each vertex's inputs and how often it appears in a minimum cover.
        features = node_features(graph)
        _, targets = exact_targets(graph)
        for vertex in range(graph.num_vertices):
            log_degree, neighbor_mean = features[vertex]
            examples.append((log_degree, neighbor_mean, targets[vertex]))

    units = []
    for _ in range(6):
        self_weight = rng.uniform(-0.5, 0.5)
        neighbor_weight = rng.uniform(-0.5, 0.5)
        bias = 0.0
        output_weight = rng.uniform(-0.5, 0.5)
        units.append((self_weight, neighbor_weight, bias, output_weight))

    output_bias = 0.0
    for epoch in range(40):
        rng.shuffle(examples)
        learning_rate = 0.03 / (1 + epoch / 10)
        for log_degree, neighbor_mean, target in examples:
            hidden, score = forward(log_degree, neighbor_mean, units, output_bias)
            # Turn the score into a probability and compare it with the target.
            probability = 1.0 / (1.0 + exp(-score))
            error = probability - target
            output_step = learning_rate * error
            output_bias -= output_step
            for i, activation in enumerate(hidden):
                self_weight, neighbor_weight, bias, output_weight = units[i]
                # Use the old output weight to find how much to change this unit.
                tanh_derivative = 1 - activation**2
                hidden_step = output_step * output_weight * tanh_derivative
                self_weight -= hidden_step * log_degree
                neighbor_weight -= hidden_step * neighbor_mean
                bias -= hidden_step
                output_weight -= output_step * activation
                units[i] = (self_weight, neighbor_weight, bias, output_weight)

    return units, output_bias
