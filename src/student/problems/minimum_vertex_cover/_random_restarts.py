"""Shared stopping policy for the two randomized cover constructors."""

from argparse import Namespace
from collections.abc import Callable
from math import isfinite
from random import Random
from time import perf_counter

from course.common.graph import Graph

DEFAULT_TIME_BUDGET = 5.0


def solve_with_restarts(
    instance: Graph,
    args: Namespace,
    attempts: int | None,
    construct: Callable[[Graph, Random, float], list[int] | None],
) -> tuple[dict, dict]:
    start = perf_counter()
    budget = getattr(args, "time_budget", None)
    if budget is None:
        budget = DEFAULT_TIME_BUDGET
    if attempts is not None and (type(attempts) is not int or attempts < 1):
        raise ValueError("attempts must be a positive integer")
    if not isfinite(budget) or budget < 0:
        raise ValueError("time_budget must be finite and nonnegative")

    deadline = start + budget
    rng = Random(getattr(args, "seed", None))
    best = None
    first_size = None
    completed = 0
    # Restart a single construction under the same deadline and keep the best cover.
    while perf_counter() < deadline and (attempts is None or completed < attempts):
        candidate = construct(instance, rng, deadline)
        if candidate is None:
            break
        completed += 1
        if best is None:
            first_size = len(candidate)
            best = candidate
        elif len(candidate) < len(best):
            best = candidate
        if not best:
            break

    if best is None:
        best = list(range(instance.num_vertices)) if instance.edges else []
        first_size = len(best)
    return {"size": len(best), "vertices": best}, {
        "time": perf_counter() - start,
        "attempts": completed,
        "first_size": first_size,
    }
