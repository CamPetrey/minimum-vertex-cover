# Experiment Results

Place experimental results here when they are required by the Final Project or needed to support and reproduce conclusions in your report or presentation.

The course runner writes both JSON and CSV for each official suite. The final
results validator reads the JSON files in this folder. The paired CSVs contain
the same trial rows in a format suitable for spreadsheets and analysis.
The final-project runs use course infrastructure v18 and the solver source at
commit `c732ea7`. The four official suites used the course manifests with one
worker and the prescribed seeds and time limits.

| Study | Official data | Supplemental data |
| --- | --- | --- |
| B1 exact-solver frontier | [CSV](exact_frontier.csv), [JSON](exact_frontier.json) | |
| B2 known-optimum quality | [CSV](quality_known.csv), [JSON](quality_known.json) | Heuristic 2 [CSV](../exploratory/checkpoint3/mvc_b2/quality_known.csv), [JSON](../exploratory/checkpoint3/mvc_b2/quality_known.json) |
| B2 heuristic scaling | [CSV](heuristic_scale.csv), [JSON](heuristic_scale.json) | Heuristic 2 [CSV](../exploratory/checkpoint3/mvc_b2/heuristic_scale.csv), [JSON](../exploratory/checkpoint3/mvc_b2/heuristic_scale.json) |
| B2 open PACE instance | | Both heuristics [CSV](../exploratory/checkpoint3/mvc_b2/challenge_open.csv), [JSON](../exploratory/checkpoint3/mvc_b2/challenge_open.json) |
| B3 edge density | [CSV](structure.csv), [JSON](structure.json) | Heuristic 2 [CSV](../exploratory/checkpoint3/mvc_b3/structure.csv), [JSON](../exploratory/checkpoint3/mvc_b3/structure.json) |
| B4 size sweep | | [Per-trial CSV](../exploratory/checkpoint3/mvc_b4/size-sweep.csv), [summary used by the plot](../exploratory/checkpoint3/mvc_b4/size-summary.json) |
| Exhaustive generated graphs | | [Edge-count breakdown CSV](../exploratory/mvc_geng/structure-by-edge-count.csv), [summary used by the plot](../exploratory/mvc_geng/summary.json) |

The generated-graph analysis also writes a machine-local per-graph table to
`experiments/local/mvc_geng/score-swaps/graph-features.csv`.
