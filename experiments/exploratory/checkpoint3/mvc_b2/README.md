# MVC B2 heuristic comparison

The standard `quality_known` and `heuristic_scale` files in `experiments/results/` contain the course runner's `heuristic1` trials. This checkout lists one member, so the default runner selects only that heuristic. The supplemental manifest here runs `heuristic2` on the same instances with the same course seeds and timeouts. Both solvers use their five-second default budget. Current H2 is deterministic, so the repeated H2 results on an instance report the same cover size.

All six course instances have known optima equal to the standalone maximum-matching bound. H2 reached OPT on all 30 trials, including the 5,000-vertex instance where H1 returned 1,871 to 1,897 vertices against an OPT of 1,500.

On [PACE instance 175](challenge_open.csv), H1 returned 2,446 to 2,452 vertices across three seeds. H2 returned 2,339 on each trial. With the matching lower bound of 1,441, the strongest observed certificate is **1,441 ≤ OPT ≤ 2,339**.

Run these commands from the repository root.

```sh
python3 tools/run_experiments.py --suite quality_known
python3 tools/run_experiments.py --suite heuristic_scale
python3 tools/run_experiments.py --all \
  --manifest experiments/exploratory/checkpoint3/mvc_b2/manifest.json \
  --output-dir experiments/exploratory/checkpoint3/mvc_b2
```
