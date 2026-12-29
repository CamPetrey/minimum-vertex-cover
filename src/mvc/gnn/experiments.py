"""Evaluate learned cover rankings and compare network sizes."""

from argparse import ArgumentParser, Namespace
from itertools import product
from math import isfinite
from time import perf_counter

from course.common.graph import Graph

from ..algorithms import heuristic1, random_heuristic
from ..algorithms.verifier import is_vertex_cover
from .model import (
    Model,
    cover_from_scores,
    initialize_model,
    node_features,
    score_vertices,
)
from .training import (
    DEFAULT_TRAINING_BUDGET,
    EVALUATION_BANDS,
    GRAPHS_PER_STAGE,
    VALIDATION_GRAPHS_PER_BAND,
    exact_targets,
    synthetic_graphs,
    train,
    train_curriculum,
)


def evaluate(graphs: list[Graph], model: Model, comparison_seconds: float) -> None:
    gaps = {"Random baseline": [], "Weighted heuristic": [], "Degree scores": [], "GNN scores": []}
    for index, graph in enumerate(graphs):
        optimum, _ = exact_targets(graph)
        args = Namespace(seed=index, time_budget=comparison_seconds)
        baseline, _ = random_heuristic.solve(graph, args)
        weighted, _ = heuristic1.solve(graph, args)
        degree_scores = []
        for vertex in range(graph.num_vertices):
            degree_scores.append(graph.degree(vertex))

        gnn_scores = score_vertices(graph, model)
        covers = {
            "Random baseline": baseline["vertices"],
            "Weighted heuristic": weighted["vertices"],
            "Degree scores": cover_from_scores(graph, degree_scores),
            "GNN scores": cover_from_scores(graph, gnn_scores),
        }
        for name, cover in covers.items():
            if not is_vertex_cover(graph, cover, len(cover)):
                raise ValueError(f"{name} returned an invalid cover on graph {index}")
            gaps[name].append(len(cover) - optimum)

    print(f"Held-out graphs: {len(graphs)}")
    for name, method_gaps in gaps.items():
        optimal_count = method_gaps.count(0)
        mean_gap = sum(method_gaps) / len(graphs)
        print(f"{name:18s}  optimal {optimal_count:3d}  mean extra vertices {mean_gap:.3f}")


def evaluate_budget(seconds: float, comparison_seconds: float) -> None:
    start = perf_counter()
    model, progress = train_curriculum(start + seconds)
    if model is None:
        raise SystemExit("Training ended before the first stage completed.")
    print(f"Trained on {progress['training_graphs']} graphs up to "
          f"{progress['training_max_vertices']} vertices across {progress['training_stages']} "
          f"batches in {perf_counter() - start:.2f}s")
    print(f"Selected validation stage: {progress['selected_stage']}")

    test_graphs = []
    test_start = GRAPHS_PER_STAGE + VALIDATION_GRAPHS_PER_BAND
    for low, high in EVALUATION_BANDS:
        graphs = synthetic_graphs(test_start + 30, low, high)
        test_graphs.extend(graphs[test_start:])
    print(f"Random and weighted constructors: {comparison_seconds:g}s per graph each.")
    evaluate(test_graphs, model, comparison_seconds)


def learned_gaps(model: Model, labeled: list[tuple[Graph, int]]) -> list[int]:
    gaps = []
    for graph, optimum in labeled:
        cover = cover_from_scores(graph, score_vertices(graph, model))
        if not is_vertex_cover(graph, cover, len(cover)):
            raise ValueError("Learned ranking produced an invalid cover")
        gaps.append(len(cover) - optimum)
    return gaps


def sweep(widths: list[int], layers: list[int], rounds: list[int], epochs: int,
          seeds: list[int]) -> None:
    """Use the same labeled examples and number of epochs for every shape."""
    training = []
    validation = []
    for low, high in EVALUATION_BANDS:
        graphs = synthetic_graphs(64, low, high)
        training.extend((graph, exact_targets(graph)[1]) for graph in graphs[:48])
        validation.extend((graph, exact_targets(graph)[0]) for graph in graphs[48:])

    print(f"Training: {len(training)} graphs (7–15 vertices), "
          f"{epochs} epochs, seeds {seeds}. Validation: {len(validation)} separate graphs.")
    print("layers  width  rounds  params  validation gap  train seconds/seed", flush=True)
    results = []
    for neighbor_rounds in rounds:
        examples = [
            (features, target)
            for graph, targets in training
            for features, target in zip(node_features(graph, neighbor_rounds), targets)
        ]
        for num_layers, width in product(layers, widths):
            models = []
            gaps = []
            start = perf_counter()
            for seed in seeds:
                initial_model = initialize_model(width, num_layers, neighbor_rounds, seed=seed)
                model = train(examples, initial_model=initial_model, epochs=epochs, seed=seed)
                if model is None:
                    raise RuntimeError("Training ended before completing the requested epochs")
                models.append(model)
            train_seconds = (perf_counter() - start) / len(seeds)
            for model in models:
                gaps.extend(learned_gaps(model, validation))
            mean_gap = sum(gaps) / len(gaps)
            parameters = models[0].parameter_count
            shape = (num_layers, width, neighbor_rounds)
            results.append((mean_gap, parameters, shape, models))
            print(f"{num_layers:6} {width:6} {neighbor_rounds:7} {parameters:7} "
                  f"{mean_gap:15.3f} {train_seconds:19.2f}", flush=True)

    _, _, best_shape, best_models = min(results, key=lambda result: result[:3])
    print(f"Selected on validation: {best_shape[0]} hidden layer(s), "
          f"width {best_shape[1]}, {best_shape[2]} neighbor round(s).")
    test = [
        (graph, exact_targets(graph)[0])
        for low, high in ((19, 21), (22, 24))
        for graph in synthetic_graphs(18, low, high)
    ]
    print(f"Larger test: {len(test)} graphs (19–24 vertices), each scored once per seed.")
    test_gaps = [gap for model in best_models for gap in learned_gaps(model, test)]
    degree_gaps = [
        len(cover_from_scores(graph, [graph.degree(v) for v in range(graph.num_vertices)])) - opt
        for graph, opt in test
    ]
    print(f"Selected model: mean extra vertices {sum(test_gaps) / len(test_gaps):.3f}")
    print(f"Degree ranking: mean extra vertices {sum(degree_gaps) / len(degree_gaps):.3f}")
    for _, _, shape, models in results:
        if shape == (1, 6, 1) and shape != best_shape:
            original_gaps = [gap for model in models for gap in learned_gaps(model, test)]
            print(f"Current solver shape: mean extra vertices "
                  f"{sum(original_gaps) / len(original_gaps):.3f}")


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise ValueError("expected a positive integer")
    return number


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=DEFAULT_TRAINING_BUDGET,
                        help="training budget for the timed evaluation")
    parser.add_argument("--comparison-seconds", type=float, default=0.05,
                        help="per-graph budget for each randomized comparator in the timed evaluation")
    parser.add_argument("--sweep", action="store_true", help="run a fixed-data architecture study")
    parser.add_argument("--widths", nargs="+", type=positive_int, default=[2, 6, 12])
    parser.add_argument("--layers", nargs="+", type=positive_int, default=[1, 2])
    parser.add_argument("--neighbor-rounds", nargs="+", type=positive_int, default=[1])
    parser.add_argument("--epochs", type=positive_int, default=20, help="epochs per model in the sweep")
    parser.add_argument("--seeds", nargs="+", type=int, default=[413, 414])
    args = parser.parse_args()
    if not isfinite(args.seconds) or args.seconds <= 0:
        parser.error("--seconds must be finite and positive")
    if not isfinite(args.comparison_seconds) or args.comparison_seconds <= 0:
        parser.error("--comparison-seconds must be finite and positive")
    if args.sweep:
        sweep(args.widths, args.layers, args.neighbor_rounds, args.epochs, args.seeds)
    else:
        evaluate_budget(args.seconds, args.comparison_seconds)


if __name__ == "__main__":
    main()
