# MVC GNN experiments

`heuristic2.py` loads the fixed parameters in `gnn/weights.json`. It scores a new graph and removes vertices while preserving a cover. Its input path imports scoring and weight loading. Exact search in `gnn/training.py` generates training labels and small evaluation references offline. All learned weights come from generated graphs, and the submitted instance never enters training.

For a fixed architecture, one scoring and removal pass takes `O(n + m + n log n)`. Each additional perturbation takes `O(m + n log n)` at most. The configured wall-clock budget controls retries, and the solver retains a feasible incumbent throughout.

## Training-time study

The same shallow architecture and evaluation instances were used at every checkpoint. Three training seeds were used at 6, 30, and 60 seconds. Seed 413 also continued to 600 seconds. The instances contain three known-OPT size groups and four separate PACE instances with unknown OPT. The PACE plot shows percent above a valid greedy-matching lower bound, so its gap measures certificate width. The degree baseline uses the same removal procedure as each learned ranking.

## Architecture study

The study screened one through four hidden layers and 2, 4, 8, and 16 units per layer, with two neighbor rounds throughout. Each shape used three seeds and the same labeled training set. Validation used separate graphs across the three known-OPT size groups. The best-scoring half advanced at each of the first two checkpoints. Among finalists, the smallest model within one seed standard error of the best validation score was selected, then evaluated on held-out known-OPT and open graphs. The frozen solver weights were chosen by comparing an architecture refit against the ten-minute checkpoint on validation graphs.

## Reproduce

From the repository root, use an unused output directory to preserve any existing results.

```sh
studydir=$(mktemp -d /tmp/mvc-gnn-study.XXXXXXXX)
export PYTHONPATH=src
gnn=mvc.gnn
python3 -m "$gnn.offline" --budgets 6 30 60 600 --seed 413 --output "$studydir/seed-413"
python3 -m "$gnn.offline" --budgets 6 30 60 --seed 414 --output "$studydir/seed-414"
python3 -m "$gnn.offline" --budgets 6 30 60 --seed 415 --output "$studydir/seed-415"
python3 -m "$gnn.study" checkpoints --checkpoints "$studydir"/seed-* --output "$studydir"
python3 -m "$gnn.study" architecture --output "$studydir"
python3 -m "$gnn.study" freeze --output "$studydir" \
  --checkpoint "$studydir/seed-413/weights-600s.json" --weights-output "$studydir/selected-weights.json"
swift experiments/exploratory/mvc_gnn/plots.swift "$studydir"
```

The plotting command uses Swift Charts on macOS and reads the study's JSON
summaries. The study also exports CSVs in the output directory. To render into
the [figure gallery](../../../presentation/figures/README.md), pass `presentation/figures` as
the second argument to the plotting script. Wall-clock checkpoints depend on
machine speed. The open graphs are available after installing the course's
optional PACE collection.
