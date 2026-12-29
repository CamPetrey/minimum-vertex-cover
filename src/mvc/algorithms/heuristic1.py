"""Minimum Vertex Cover using randomized, degree-weighted construction."""

from argparse import Namespace
from random import Random
from time import perf_counter

from course.common.graph import Graph

from ._random_restarts import solve_with_restarts


class _VertexWeights:
    """Store cumulative weights in a Fenwick tree for sampling and updates."""

    def __init__(self, weights: list[int]):
        self.tree = [0, *weights]
        self.total = sum(weights)
        self.first_step = 1 << max(0, len(weights).bit_length() - 1)
        for index in range(1, len(self.tree)):
            parent = index + (index & -index)
            if parent < len(self.tree):
                self.tree[parent] += self.tree[index]

    def add(self, vertex: int, change: int) -> None:
        self.total += change
        index = vertex + 1
        while index < len(self.tree):
            self.tree[index] += change
            index += index & -index

    def draw(self, rng: Random) -> int:
        rank = rng.randrange(self.total)
        index = 0
        step = self.first_step
        while step:
            next_index = index + step
            if next_index < len(self.tree) and self.tree[next_index] <= rank:
                index = next_index
                rank -= self.tree[index]
            step >>= 1
        return index


def _construct(instance: Graph, rng: Random, deadline: float) -> list[int] | None:
    degrees = [instance.degree(vertex) for vertex in range(instance.num_vertices)]
    # Sampling by degree alone has the probabilities of a uniform uncovered edge
    # followed by a fair endpoint choice. Squaring gives higher degrees more weight.
    weights = _VertexWeights([degree**2 for degree in degrees])
    cover = []

    while weights.total:
        if perf_counter() >= deadline:
            return None
        vertex = weights.draw(rng)
        cover.append(vertex)
        weights.add(vertex, -(degrees[vertex] ** 2))
        degrees[vertex] = 0
        for neighbor in instance.neighbors(vertex):
            degree = degrees[neighbor]
            if degree:
                degrees[neighbor] = degree - 1
                weights.add(neighbor, (degree - 1) ** 2 - degree**2)

    return cover


def solve(
    instance: Graph,
    args: Namespace,
    attempts: int | None = None,
    *,
    record_choices: bool = False,
    profile_attempts: bool = False,
) -> tuple[dict, dict]:
    """Keep the smallest cover across weighted randomized attempts."""
    return solve_with_restarts(
        instance,
        args,
        attempts,
        _construct,
        record_choices=record_choices,
        profile_attempts=profile_attempts,
    )
