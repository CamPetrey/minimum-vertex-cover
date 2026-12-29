"""Minimum Vertex Cover — second heuristic solver."""

# STUDENT IMPLEMENTATION FILE — Final Project for three-person teams
# Keep the required solve() signature and return structure.

from argparse import Namespace
from bisect import bisect_right
from collections.abc import Iterator
from math import isfinite
from time import perf_counter

from course.common.graph import Graph

from ..gnn.model import cover_from_scores, score_vertices
from ..gnn.weights import frozen_model
from ._random_restarts import DEFAULT_TIME_BUDGET


def _score_swap_pairs(
    scores: list[float], deadline: float
) -> Iterator[tuple[int, int]]:
    ranked = sorted(range(len(scores)), key=lambda vertex: (scores[vertex], vertex))
    ranked_scores = [scores[vertex] for vertex in ranked]
    first_unequal = 0
    for i in range(len(ranked) - 1):
        if i == first_unequal:
            # Find the end of this tie group once for all its anchors.
            first_unequal = bisect_right(ranked_scores, ranked_scores[i], lo=i + 1)
            if first_unequal == len(ranked):
                return
        for j in range(first_unequal, len(ranked)):
            if perf_counter() >= deadline:
                return
            yield ranked[i], ranked[j]


def solve(
    instance: Graph,
    args: Namespace,
    *,
    max_attempts: int | None = None,
    record_choices: bool = False,
    profile_attempts: bool = False,
) -> tuple[dict, dict]:
    """Return a solution dictionary and statistics for completed constructions."""
    start_time = perf_counter()
    budget = getattr(args, "time_budget", None)
    if budget is None:
        budget = DEFAULT_TIME_BUDGET
    if not isfinite(budget) or budget < 0:
        raise ValueError("time_budget must be finite and nonnegative")
    if max_attempts is not None and (type(max_attempts) is not int or max_attempts < 1):
        raise ValueError("max_attempts must be a positive integer")
    if profile_attempts and max_attempts is None:
        raise ValueError("profiling requires an explicit attempt limit")
    deadline = start_time + budget

    # Preserve a feasible cover if the budget expires during scoring.
    vertices = list(range(instance.num_vertices)) if instance.edges else []
    degree_scores = [instance.degree(vertex) for vertex in range(instance.num_vertices)]
    attempts = 0
    attempt_sizes = [] if profile_attempts else None
    degree_removal_order = [] if record_choices else None
    try:
        vertices = cover_from_scores(
            instance,
            degree_scores,
            deadline=deadline,
            removal_order=degree_removal_order,
        )
        attempts += 1
        if attempt_sizes is not None:
            attempt_sizes.append(len(vertices))
    except TimeoutError:
        degree_removal_order = None
    first_size = len(vertices)

    gnn_scores = None
    gnn_first_size = None
    gnn_removal_order = None
    if (
        instance.edges
        and (max_attempts is None or attempts < max_attempts)
        and perf_counter() < deadline
    ):
        gnn_removal_order = [] if record_choices else None
        try:
            trained_scores = score_vertices(instance, frozen_model(), deadline=deadline)
            candidate = cover_from_scores(
                instance,
                trained_scores,
                deadline=deadline,
                removal_order=gnn_removal_order,
            )
        except TimeoutError:
            gnn_removal_order = None
        else:
            gnn_scores = trained_scores
            gnn_first_size = len(candidate)
            attempts += 1
            if attempt_sizes is not None:
                attempt_sizes.append(gnn_first_size)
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

    if (
        gnn_scores is not None
        and len(vertices) > lower_bound
        and (max_attempts is None or attempts < max_attempts)
        and perf_counter() < deadline
    ):
        for left, right in _score_swap_pairs(gnn_scores, deadline):
            swapped_scores = gnn_scores.copy()
            swapped_scores[left], swapped_scores[right] = (
                gnn_scores[right],
                gnn_scores[left],
            )
            if perf_counter() >= deadline:
                break
            try:
                candidate = cover_from_scores(
                    instance, swapped_scores, deadline=deadline
                )
            except TimeoutError:
                break
            if len(candidate) < len(vertices):
                vertices = candidate
            attempts += 1
            if attempt_sizes is not None:
                attempt_sizes.append(len(candidate))
            if len(vertices) <= lower_bound or attempts == max_attempts:
                break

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

    if record_choices:
        statistics["degree_removal_order"] = degree_removal_order
        statistics["gnn_removal_order"] = gnn_removal_order
    if attempt_sizes is not None:
        statistics["attempt_sizes"] = attempt_sizes
    return solution, statistics
