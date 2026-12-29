# Figure gallery

## Figures

| Figure | What it shows |
| --- | --- |
| [Exact-search frontier](exact-frontier.png) | Exhaustive and improved exact wall time on complete bipartite graphs, disjoint stars, and disjoint triangles. The improved solver finished all 15 course cases. |
| [Solver runtime by graph size](improved-exact-time-limit.png) | Median wall-time lines for improved exact search, H1, and H2 across 20–1,500 vertices. Each size has 25 random graphs. H1 and H2 each get 0.5 seconds per run. Open triangles mark where the exact median exceeds 2 seconds. |
| [Improved exact search crossover](improved-exact-crossover.png) | Exact-solver wall time in seconds by vertex count, with one-vertex steps around the 0.5-second crossover, a band for the middle 50% of runs, and markers for medians over 2 seconds. |
| [Improved exact scaling on larger graphs](improved-exact-scaling.png) | Median wall time for improved exact search on five random graphs per size from 10 to 140 vertices, with all runs completed. |
| [Matching-bound gap by graph size](matching-bound-gap-by-size.png) | The percent and vertex-count shortfall from certified OPT for planted bipartite graphs, sparse and denser random blocks, and disjoint triangles from 30 to 960 vertices. |
| [Computed matching bound and certified OPT](matching-bound-vs-opt-by-size.png) | Computed bounds and certified optimum cover sizes in vertices for the same four graph families. |
| [PACE challenge quality](pace-challenge-quality.png) | Per-instance H1 and H2 cover sizes on all 20 course PACE instances, expressed as a percent above a valid matching lower bound. H1 intervals show the spread across 25 seeds per graph. |
| [Heuristic quality by graph structure](heuristic-quality-by-structure.png) | H1 spread across 25 seeds per graph and H2 medians on sparse, medium, and dense planted bipartite graphs and random block graphs. All graphs have 300 vertices and certified optima. |
| [Heuristic quality by size](heuristic-gap-by-size.png) | Mean gap above the optimum from 10 to 960 vertices, with 24 randomly generated graphs per size and a 100 ms budget. The dashed marker shows the largest size used in GNN training. |
| [First versus final miss rates](first-vs-final-miss-rate.png) | How often H1 and H2 miss the optimum at the first construction and after retries on all distinct 6-, 7-, and 8-vertex graph structures. |
| [First-cover misses by graph type and density](miss-rate-by-density-and-type.png) | First-cover miss rates for bipartite and nonbipartite eight-vertex graphs matched by edge count. |
| [Heuristic runtime by graph type and density](geng-runtime-by-density-and-type.png) | Recorded H1 and H2 wall time on the same eight-vertex `geng` groups, with bipartite and nonbipartite graphs compared at each edge count. |
| [A first-GNN-cover failure](gnn-failure-covers.png) | A unique four-vertex optimum alongside a five-vertex first GNN cover. The diagram shows how the first removal forced three other vertices into the cover and how retries recovered the optimum. |
| [Missing-edge patterns](gnn-missing-edge-patterns.png) | First GNN cover size for each structure obtained by removing up to three edges from the complete bipartite graph K₄,₄. |
| [Score-swap retry policies](gnn-retry-policies.png) | Among trials where both starting covers missed, the fraction still above optimum as the swap budget rises for rank-order, highest-partner-first, and randomized swaps. |
| [H2 candidate-gap distribution](h2-candidate-gaps.png) | Spread of the average candidate gap within 879 difficult eight-vertex trials, compared with the mean gap of the best candidate from each trial. |
| [GNN training time](training-time.png) | GNN ranking versus degree ranking across four training checkpoints and four evaluation groups, including four open PACE cases. Blue bars show the range of training-seed means where multiple seeds were used. |
| [GNN layers and width](layers-and-width.png) | Mean validation gap across model depths, widths, and training checkpoints, with the chosen one-layer, eight-unit model marked. |

Reproduction and data are available in the [course exact frontier](../../experiments/exploratory/checkpoint3/mvc_b1/README.md), [size sweep](../../experiments/exploratory/checkpoint3/mvc_b4/README.md), [generated-graph study](../../experiments/exploratory/mvc_geng/README.md), and [GNN study](../../experiments/exploratory/mvc_gnn/README.md).

## PDFs

- The foundation report covers the decision problem, verifier, exhaustive search, and proposed improvements. [Checkpoint 1](../../reports/checkpoint1.pdf)
- The improved-algorithms report embeds three early figures. Page 2 compares exact search work on paths, disjoint edges, and random graphs. Page 3 shows the older randomized heuristic's cover sizes and best-so-far across time budgets. Page 4 compares solver times and exact search work across five graph instances. [Checkpoint 2](../../reports/checkpoint2.pdf)
