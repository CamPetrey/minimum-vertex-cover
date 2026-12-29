"""Run the MVC GNN training and architecture experiments."""

from pathlib import Path
import sys

SRC = Path(__file__).resolve().parents[2] / "src"
sys.path.insert(0, str(SRC))

from mvc.gnn.experiments import main

if __name__ == "__main__":
    main()
