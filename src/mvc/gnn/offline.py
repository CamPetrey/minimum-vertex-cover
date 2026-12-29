"""Train once and write frozen checkpoints at wall-clock budgets."""

from argparse import ArgumentParser
from pathlib import Path
from time import perf_counter

from .model import Model, initialize_model
from .training import synthetic_graphs, train_curriculum
from .weights import save_weights


def train_checkpoints(budgets: list[int], output: Path, width: int, layers: int,
                      rounds: int, seed: int) -> None:
    budgets = sorted(set(budgets))
    output.mkdir(parents=True, exist_ok=True)
    validation = [
        graph
        for index, (low, high) in enumerate(((10, 15), (20, 25), (45, 55)))
        for graph in synthetic_graphs(15, low, high, seed=1701 + index)
    ]
    start = perf_counter()
    last = None
    next_budget = 0

    def save_due(elapsed: float) -> None:
        nonlocal next_budget
        while next_budget < len(budgets) and budgets[next_budget] <= elapsed:
            budget = budgets[next_budget]
            if last is None:
                raise RuntimeError(f"No complete training stage within {budget} seconds")
            model, progress, completed_at = last
            path = output / f"weights-{budget}s.json"
            save_weights(path, model, {
                **progress,
                "budget_seconds": budget,
                "completed_stage_seconds": round(completed_at, 4),
                "seed": seed,
                "width": width,
                "hidden_layers": layers,
                "neighbor_rounds": rounds,
                "label_source": "synthetic trees, bipartite graphs, and general random graphs",
                "training_graph_seed": 412,
                "validation_graph_seeds": [1701, 1702, 1703],
            })
            print(f"{budget}s: stage {progress['selected_stage']}, "
                  f"selected training max n={progress['selected_max_vertices']} → {path}", flush=True)
            next_budget += 1

    def record(model: Model, progress: dict[str, int]) -> None:
        nonlocal last
        elapsed = perf_counter() - start
        save_due(elapsed)
        last = model, progress.copy(), elapsed

    train_curriculum(
        start + budgets[-1],
        initial_model=initialize_model(width, layers, rounds, seed=seed),
        validation_graphs=validation,
        on_stage=record,
    )
    save_due(budgets[-1])


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--budgets", nargs="+", type=int, default=[6, 30, 60, 600])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--width", type=int, default=2)
    parser.add_argument("--layers", type=int, default=1)
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--seed", type=int, default=413)
    args = parser.parse_args()
    if min([*args.budgets, args.width, args.layers, args.rounds]) < 1:
        parser.error("budgets and network sizes must be positive")
    train_checkpoints(args.budgets, args.output, args.width, args.layers, args.rounds, args.seed)


if __name__ == "__main__":
    main()
