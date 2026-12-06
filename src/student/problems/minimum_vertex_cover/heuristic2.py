"""Minimum Vertex Cover — second heuristic solver."""

# STUDENT IMPLEMENTATION FILE — Final Project for three-person teams
# Keep the required solve() signature and return structure.

from argparse import Namespace
from math import isfinite
from random import Random
from time import perf_counter

from course.common.graph import Graph
from ._random_restarts import DEFAULT_TIME_BUDGET
from .gnn.model import cover_from_scores, score_vertices
from .gnn.weights import frozen_model

NOISE_LEVELS = (0.15, 0.5, 1.5)


def solve(instance: Graph, args: Namespace) -> tuple[dict, dict]:
    """Return a solution dictionary and a statistics dictionary."""
    start_time = perf_counter()
    budget = getattr(args, "time_budget", None)
    if budget is None:
        budget = DEFAULT_TIME_BUDGET
    if not isfinite(budget) or budget < 0:
        raise ValueError("time_budget must be finite and nonnegative")
    deadline = start_time + budget

    # Preserve a feasible cover if the budget expires during scoring.
    vertices = list(range(instance.num_vertices)) if instance.edges else []
    scores = [instance.degree(vertex) for vertex in range(instance.num_vertices)]
    attempts = 0
    try:
        vertices = cover_from_scores(instance, scores, deadline=deadline)
        attempts += 1
    except TimeoutError:
        pass
    first_size = len(vertices)

    gnn_first_size = None
    if instance.edges and perf_counter() < deadline:
        try:
            trained_scores = score_vertices(instance, frozen_model(), deadline=deadline)
            candidate = cover_from_scores(instance, trained_scores, deadline=deadline)
        except TimeoutError:
            pass
        else:
            scores = trained_scores
            gnn_first_size = len(candidate)
            attempts += 1
            if len(candidate) < len(vertices):
                vertices = candidate

    # Disjoint edges each require a different cover vertex.
    matched = set()
    for index, (u, v) in enumerate(instance.edges):
        if index % 256 == 0 and perf_counter() >= deadline:
            break
        if u not in matched and v not in matched:
            matched.update((u, v))
    lower_bound = len(matched) // 2

    seed = getattr(args, "seed", None)
    rng = Random(412 if seed is None else seed)
    noise_index = 0
    while len(vertices) > lower_bound and perf_counter() < deadline:
        noise = NOISE_LEVELS[noise_index]
        perturbed_scores = [score + rng.uniform(-noise, noise) for score in scores]
        try:
            candidate = cover_from_scores(instance, perturbed_scores, deadline=deadline)
        except TimeoutError:
            break
        if len(candidate) < len(vertices):
            vertices = candidate
        attempts += 1
        noise_index = (noise_index + 1) % len(NOISE_LEVELS)

    solution = {
        "size": len(vertices),
        "vertices": vertices,
    }

    statistics = {
        "time": perf_counter() - start_time,
        "attempts": attempts,
        "first_size": first_size,
        "gnn_first_size": gnn_first_size,
        "matching_lower_bound": lower_bound,
    }

    return solution, statistics
