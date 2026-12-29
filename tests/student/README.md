# Student tests

Run the verifier and exhaustive-search unit tests from the repository root.

```sh
python3 -m unittest discover -s tests/student -p '*_tests.py'
```

Run `python3 tests/student/h2_tests.py` for the GNN heuristic checks. The [H1 time-budget comparison](h1_tests.py) is a standalone plotting script that requires Matplotlib.
