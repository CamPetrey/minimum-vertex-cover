# MVC B3 structure results

The course suite holds graph size at 300 vertices and OPT at 120. It varies edge density across three bipartite graphs per density. Both heuristics used the same five course seeds on each graph and their default five-second budget. All 90 trials returned valid covers, and the course matching bound was 120 on every graph.

| Density | Edges | Heuristic 1 median cover (range) | Heuristic 2 median cover (range) | Heuristic 2 median wall time |
|---|---:|---:|---:|---:|
| Sparse | 741–789 | 148 (140–152) | 120 (120–120) | 5.053 s |
| Medium | 2,668–2,764 | 140 (136–145) | 120 (120–120) | 0.055 s |
| Dense | 7,607–7,698 | 140 (138–142) | 120 (120–120) | 0.061 s |

Heuristic 1 improved from sparse to medium, then stayed at the same median gap at high density. Its median number of completed attempts fell from 7,416 to 3,183 to 1,263 as each construction had more edges to process. One plausible explanation for the quality improvement is that degree better identifies the planted cover side as density rises. Across the three graphs in each group, the median number of planted cover vertices among the 120 highest-degree vertices was 72, 99, and 115, with degree ties broken by vertex ID. The role of degree remains a hypothesis because the solver updates residual degrees after every randomized pick.

Heuristic 2 reached OPT in all 45 trials. The first learned ranking reached OPT on one of the three sparse graphs and all six medium and dense graphs. The degree-only ranking reached OPT on zero sparse, two medium, and three dense graphs. On the sparse graphs, H2's internal greedy matching bound was 118–119, so the solver continued swapping until the deadline after finding a cover of size 120. On the medium and dense graphs, the matching certified the cover after the two initial constructions.

Run these commands from the repository root to reproduce the comparison.

```sh
python3 tools/run_experiments.py --suite structure
python3 tools/run_experiments.py --suite structure \
  --manifest experiments/exploratory/checkpoint3/mvc_b3/manifest.json \
  --output-dir experiments/exploratory/checkpoint3/mvc_b3
```

The first command records Heuristic 1 in `experiments/results/` under the current roster. The supplemental manifest changes the algorithm selection to Heuristic 2 and references the same course instances, seeds, and timeouts.
