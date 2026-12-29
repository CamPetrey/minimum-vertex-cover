# Minimum Vertex Cover

Cam Petrey’s project for *Beyond Brute Force*. It compares exhaustive search and branch-and-bound with two time-budgeted heuristics, including a graph neural network trained offline. It also implements a vertex-cover verifier and a maximum-matching lower bound.

## Run a solver

Use Python 3.10 or newer. The solvers and benchmark runner use the Python standard library. Run the commands below from the repository root.

```sh
python3 src/solve.py tests/public/minimum_vertex_cover/instances/cycle5.txt \
  --problem mvc --algorithm improved
```

The solver prints a JSON object containing the chosen vertices, cover size, and search statistics. Available algorithms are `exhaustive`, `improved`, `heuristic1`, and `heuristic2`. The heuristics also accept `--seed` and `--time-budget` in seconds.

## Test and reproduce

```sh
python3 tools/run_cp1_tests.py
python3 tools/run_cp2_tests.py
python3 tools/run_experiments.py --suite readiness --output-dir experiments/local/readiness
python3 tools/validate_final_results.py
```

The readiness suite uses bundled graphs. Use `--output-dir` for reruns to preserve the saved results. For the optional PACE 2019 challenge, run `python3 tools/setup_project.py` to download its benchmark data, then select `--suite challenge_open`. The benchmark and study guides document longer runs and optional tools such as nauty’s `geng`, Matplotlib, and Swift Charts on macOS.

## Browse the project

| Location | Contents |
| --- | --- |
| [Presentation](presentation/README.md) | PowerPoint and figure gallery |
| [Reports](reports/README.md) | Final and checkpoint reports |
| [Experiments](experiments/README.md) | Study scripts and reproduction commands |
| [Saved results](experiments/results/README.md) | CSV and JSON from the final benchmark runs |
| [Benchmarks](benchmarks/minimum_vertex_cover/README.md) | Graph families, suites, and PACE data provenance |
| [Algorithms](src/mvc/algorithms/) | Exact solvers, heuristics, matching bound, and verifier |
| [GNN](src/mvc/gnn/) | Model, frozen weights, and training code |
| [Tools](tools/) | Experiment runner, test runners, and benchmark setup |
| [Course infrastructure](COURSE_INFRASTRUCTURE.md) | Provenance for the shared code and benchmark assets |

The project uses an MVC-only adaptation of the *Beyond Brute Force* course infrastructure, version 18.
