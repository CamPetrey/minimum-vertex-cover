# Experiments

Use this directory for experimental work and results produced during *Beyond Brute Force*.

The experiment folders are organized as follows.

```text
experiments/
├── scripts/                  experiment and analysis scripts
├── results/                  official course-runner results
├── local/                    machine-local files ignored by Git
└── exploratory/              study-specific scripts, summaries, and data
```

Browse the [Checkpoint 3 studies](exploratory/checkpoint3/README.md),
[generated-graph study](exploratory/mvc_geng/README.md),
[GNN study](exploratory/mvc_gnn/README.md), and the
[figure gallery](../presentation/figures/README.md). For a guide to the CSV files, see the
[results inventory](results/README.md).

The course experiment runner writes its per-suite JSON and CSV output to
`experiments/results/` by default. For example, running the `structure` suite
creates stable `structure.json` and `structure.csv` files there, along with
timestamped copies of that run.

## `scripts/`

Place team-created scripts used to run, summarize, or analyze experiments here. Files needed to reproduce important results should be committed to Git.

## `results/`

Place experimental results that are required by the Final Project or needed to support and reproduce conclusions here. These files are part of the project repository and should be committed when appropriate.

## `local/`

Use `local/` only for disposable or machine-local intermediate files, such as very large temporary outputs that do not belong in the repository.

With the exception of `local/README.md`, files in `experiments/local/` are ignored by Git. They are therefore **not backed up by GitHub and are not included in normal repository submissions**.

Do not put required source code, benchmark instances, final results, project artifacts, or anything needed to reproduce your conclusions in `experiments/local/`.
