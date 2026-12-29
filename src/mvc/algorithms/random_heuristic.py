"""Minimum Vertex Cover baseline using uniform random endpoint choices."""

from argparse import Namespace
from random import Random
from time import perf_counter

from course.common.graph import Graph

from ._random_restarts import solve_with_restarts


def _construct(instance: Graph, rng: Random, deadline: float) -> list[int] | None:
    edges = list(instance.edges)
    rng.shuffle(edges)
    cover = []
    selected = set()
    for index, (u, v) in enumerate(edges):
        if index % 256 == 0 and perf_counter() >= deadline:
            return None
        if u in selected or v in selected:
            continue
        vertex = rng.choice((u, v))
        cover.append(vertex)
        selected.add(vertex)
    return cover


def solve(
    instance: Graph, args: Namespace, attempts: int | None = None
) -> tuple[dict, dict]:
    """Keep the smallest cover across uniform randomized attempts."""
    return solve_with_restarts(instance, args, attempts, _construct)
