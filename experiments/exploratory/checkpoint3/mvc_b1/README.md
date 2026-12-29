# MVC B1 exact-solver frontier

The course runner compared the exhaustive and improved exact solvers on three
graph families. Both solvers returned the correct optimum on all 15 instances.
On the 26-vertex complete bipartite graph, exhaustive search took 25.97 s of
wall time and checked 30,066,982 candidate subsets. The improved solver took
0.05 s and pruned at the root. On eight disjoint triangles, the improved
solver also pruned at the root because its clique bound certified the greedy
cover of size 16. The standalone maximum-matching bound on this graph was 8.

See the [wall-time figure](../../../../presentation/figures/exact-frontier.png),
[trial CSV](../../../results/exact_frontier.csv), and
[official JSON](../../../results/exact_frontier.json).

Run from the repository root to reproduce the official suite and render its
figure. The plotting script requires Matplotlib.

```sh
python3 tools/run_experiments.py --suite exact_frontier --jobs 1
python3 experiments/exploratory/checkpoint3/mvc_b1/plot_frontier.py
```
