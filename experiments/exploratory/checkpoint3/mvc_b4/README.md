# MVC B4 graph-size sweep

The sweep compares both heuristics on 24 generated graphs at each size from
10 to 960 vertices. The [trial CSV](size-sweep.csv) records each graph and
heuristic outcome. The [summary JSON](size-summary.json) contains the
size-group averages used in the [plot](../../../../presentation/figures/heuristic-gap-by-size.png).

With 100 ms per heuristic per graph, the average gap at 960 vertices was
16.54% for randomized degree and 1.75% for GNN-assisted score swaps. Both
heuristics are evaluated against certified optima for these generated graphs.

Run from the repository root. The first command refreshes the CSV and summary.
The second renders the plot from the saved summary using Swift Charts on macOS.

```sh
study=experiments/exploratory/checkpoint3/mvc_b4
PYTHONPATH=src python3 "$study/size_sweep.py"
swift "$study/plot.swift" "$study" presentation/figures
```
