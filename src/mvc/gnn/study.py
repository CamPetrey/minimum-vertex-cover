"""Measure frozen checkpoints and select architecture by validation."""

import csv
import json
from argparse import ArgumentParser
from dataclasses import dataclass
from itertools import product
from math import sqrt
from pathlib import Path
from statistics import mean, stdev
from time import perf_counter

from ..algorithms.verifier import is_vertex_cover
from .model import (
    Model,
    cover_from_scores,
    initialize_model,
    node_features,
    score_vertices,
)
from .study_data import Case, known_cases, open_cases
from .training import EVALUATION_BANDS, exact_targets, synthetic_graphs, train
from .weights import read_weights, save_weights

ROOT = Path(__file__).resolve().parents[3]
DEPTHS = (1, 2, 3, 4)
WIDTHS = (2, 4, 8, 16)
EPOCH_MILESTONES = (8, 24, 48)
SEEDS = (413, 414, 415)


def write_rows(path: Path, rows: list[dict], *, plot_data: bool = False) -> None:
    if plot_data:
        path.with_suffix(".json").write_text(
            json.dumps(rows, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
    with path.with_suffix(".csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def measure(case: Case, model: Model | None) -> tuple[int, float, float]:
    start = perf_counter()
    if model is None:
        scores = [case.graph.degree(v) for v in range(case.graph.num_vertices)]
    else:
        scores = score_vertices(case.graph, model)
    cover = cover_from_scores(case.graph, scores)
    seconds = perf_counter() - start
    if not is_vertex_cover(case.graph, cover, len(cover)) or len(cover) < case.reference:
        raise ValueError(f"{case.name}: invalid cover or reference")
    gap = 100 * (len(cover) - case.reference) / max(1, case.reference)
    return len(cover), gap, seconds


def measure_checkpoints(checkpoint_dirs: list[Path], output: Path) -> None:
    cases = known_cases(8309, repetitions=2)
    cases.extend(open_cases(ROOT / "benchmarks/minimum_vertex_cover"))
    baselines = [measure(case, None) for case in cases]
    rows = []
    groups = {}
    paths = sorted(path for directory in checkpoint_dirs for path in directory.glob("weights-*s.json"))
    if not paths:
        raise ValueError(f"No weights checkpoints in {checkpoint_dirs}")
    for path in paths:
        metadata = json.loads(path.read_text(encoding="utf-8"))["training"]
        model = read_weights(path)
        budget = metadata["budget_seconds"]
        for case, (degree_size, degree_gap, degree_seconds) in zip(cases, baselines):
            cover_size, gap, seconds = measure(case, model)
            row = {
                "budget": budget, "training_seed": metadata["seed"],
                "selected_max_vertices": metadata["selected_max_vertices"],
                "id": case.name, "group": case.group, "family": case.family,
                "vertices": case.graph.num_vertices, "edges": len(case.graph.edges),
                "reference_kind": case.reference_kind, "reference": case.reference,
                "gnn_cover": cover_size, "gnn_gap": gap, "gnn_seconds": seconds,
                "degree_cover": degree_size, "degree_gap": degree_gap,
                "degree_seconds": degree_seconds,
            }
            rows.append(row)
            groups.setdefault((budget, case.group), []).append(row)
    summary = []
    for (budget, group), records in sorted(groups.items()):
        seed_scores = {}
        for row in records:
            seed_scores.setdefault(row["training_seed"], []).append(row["gnn_gap"])
        scores = [mean(gaps) for gaps in seed_scores.values()]
        entry = {
            "group": group, "budget": budget, "count": len({row["id"] for row in records}),
            "seeds": len(scores), "gnn": mean(scores), "gnn_min": min(scores), "gnn_max": max(scores),
            "degree": mean(row["degree_gap"] for row in records),
        }
        summary.append(entry)
        print(f"{budget:3}s {group:6} n={entry['count']:2}  seeds={len(scores)}  "
              f"GNN {entry['gnn']:6.2f}%  degree {entry['degree']:6.2f}%", flush=True)
    write_rows(output / "learning-curve", rows)
    write_rows(output / "learning-summary", summary, plot_data=True)


@dataclass
class ShapeTrial:
    depth: int
    width: int
    models: list[Model]
    trained_seconds: float = 0


def group_score(cases: list[Case], model: Model) -> float:
    gaps = {}
    for case in cases:
        gaps.setdefault(case.group, []).append(measure(case, model)[1])
    return mean(mean(group) for group in gaps.values())


def architecture_examples() -> list[tuple[tuple[float, ...], float]]:
    examples = []
    for low, high in EVALUATION_BANDS:
        for graph in synthetic_graphs(48, low, high, seed=412):
            _, targets = exact_targets(graph)
            examples.extend(zip(node_features(graph, 2), targets))
    return examples


def select_shape(history: list[dict]) -> dict:
    final_epoch = max(row["epochs"] for row in history)
    final = [row for row in history if row["epochs"] == final_epoch]
    best = min(final, key=lambda row: row["gap"])
    seed_scores = best["seed_gaps"]
    margin = stdev(seed_scores) / sqrt(len(seed_scores))
    return min((row for row in final if row["gap"] <= best["gap"] + margin),
               key=lambda row: (row["parameters"], row["gap"]))


def compare_architectures(output: Path) -> None:
    validation = known_cases(4379, repetitions=2)
    examples = architecture_examples()

    candidates = [
        ShapeTrial(depth, width, [initialize_model(width, depth, 2, seed=seed) for seed in SEEDS])
        for depth, width in product(DEPTHS, WIDTHS)
    ]
    history = []
    start_epoch = 0
    for target_epoch in EPOCH_MILESTONES:
        rated = []
        for trial in candidates:
            start = perf_counter()
            for index, seed in enumerate(SEEDS):
                model = train(examples, initial_model=trial.models[index], seed=seed,
                              epochs=target_epoch - start_epoch, start_epoch=start_epoch)
                if model is None:
                    raise RuntimeError("Architecture run ended before finishing its epochs")
                trial.models[index] = model
            trial.trained_seconds += perf_counter() - start
            scores = [group_score(validation, model) for model in trial.models]
            params = trial.models[0].parameter_count
            row = {
                "depth": trial.depth, "width": trial.width, "epochs": target_epoch,
                "parameters": params, "gap": mean(scores), "seed_gaps": scores,
                "training_seconds_per_seed": trial.trained_seconds / len(SEEDS),
            }
            history.append(row)
            rated.append((row["gap"], params, trial))
            print(f"{target_epoch:2} epochs  {trial.depth} layers × {trial.width:2} units  "
                  f"{row['gap']:6.3f}% validation gap", flush=True)
        rated.sort(key=lambda item: (item[0], item[1]))
        candidates = [item[2] for item in rated[:max(1, (len(rated) + 1) // 2)]]
        start_epoch = target_epoch
    shape = select_shape(history)
    selected = next(trial for _, _, trial in rated
                    if (trial.depth, trial.width) == (shape["depth"], shape["width"]))
    print(f"Selected on validation: {selected.depth} hidden layers × {selected.width} units",
          flush=True)
    write_rows(output / "architecture", history, plot_data=True)
    test_architecture(output, selected)


def test_architecture(output: Path, selected: ShapeTrial) -> None:
    # Open graphs are scored once the architecture has already been selected.
    test = known_cases(8309, repetitions=2) + open_cases(ROOT / "benchmarks/minimum_vertex_cover")
    test_rows = []
    for case in test:
        degree_gap = measure(case, None)[1]
        test_rows.append({
            "id": case.name, "group": case.group, "vertices": case.graph.num_vertices,
            "depth": selected.depth, "width": selected.width,
            "gnn_gap": mean(measure(case, model)[1] for model in selected.models),
            "degree_gap": degree_gap,
        })
    write_rows(output / "architecture-test", test_rows)


def select_frozen_weights(output: Path, checkpoint: Path, destination: Path) -> None:
    history = json.loads((output / "architecture.json").read_text(encoding="utf-8"))
    shape = select_shape(history)
    epochs = shape["epochs"]
    seed = min(zip(shape["seed_gaps"], SEEDS))[1]
    examples = architecture_examples()
    models = []
    for model_seed in SEEDS:
        model = train(examples, epochs=epochs, seed=model_seed,
                      initial_model=initialize_model(shape["width"], shape["depth"], 2, seed=model_seed))
        if model is None:
            raise RuntimeError("Final architecture refit did not finish")
        models.append(model)
    test_architecture(output, ShapeTrial(shape["depth"], shape["width"], models))

    candidates = [
        ("architecture", models[SEEDS.index(seed)], {
            "seed": seed, "epochs": epochs, "width": shape["width"], "hidden_layers": shape["depth"],
            "neighbor_rounds": 2, "max_training_vertices": 15, "training_graphs": 144,
            "training_graph_seed": 412,
            "label_source": "exact labels for synthetic graphs generated offline",
        }),
        ("ten-minute", read_weights(checkpoint),
         json.loads(checkpoint.read_text(encoding="utf-8"))["training"]),
    ]
    validation = known_cases(4379, repetitions=2)
    scores = [group_score(validation, candidate) for _, candidate, _ in candidates]
    winner = min(range(len(candidates)), key=lambda i: (scores[i], candidates[i][1].parameter_count))
    rows = [
        {"candidate": name, "validation_gap": score, "parameters": candidate.parameter_count,
         "selected": i == winner}
        for i, ((name, candidate, _), score) in enumerate(zip(candidates, scores))
    ]
    write_rows(output / "frozen-selection", rows)
    name, selected, metadata = candidates[winner]
    save_weights(destination, selected, {
        **metadata, "selected_candidate": name, "validation_gap_percent": scores[winner],
        "validation_graph_seed": 4379,
    })
    for row in rows:
        print(f"{row['candidate']}: {row['validation_gap']:.4f}% validation gap, "
              f"{row['parameters']} parameters")
    print(f"Frozen weights from {name}: {destination}")


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("study", choices=("checkpoints", "architecture", "freeze"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--checkpoints", type=Path, nargs="+")
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--weights-output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.study == "checkpoints":
        if args.checkpoints is None:
            parser.error("checkpoints study requires --checkpoints")
        measure_checkpoints(args.checkpoints, args.output)
    elif args.study == "architecture":
        compare_architectures(args.output)
    else:
        if args.checkpoint is None or args.weights_output is None:
            parser.error("freeze requires --checkpoint and --weights-output")
        select_frozen_weights(args.output, args.checkpoint, args.weights_output)


if __name__ == "__main__":
    main()
