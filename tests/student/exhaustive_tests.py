# Quick checks to test the functionality of verifier.
import sys
from pathlib import Path

# Allow running this file directly from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from argparse import Namespace

from course.common.graph import Graph
from mvc.algorithms.exhaustive import solve

graph1 = Graph.from_edges(6, [(0, 2), (0, 1), (0, 4), (2, 5), (1, 3)])
graph2 = Graph.from_edges(6, [(0, 1), (1, 3), (2, 3), (4, 5)])
# Complete graph: every vertex connects to every other vertex.
graph3 = Graph.from_edges(4, [(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)])
# Star graph: vertex 0 connects to every other vertex.
graph4 = Graph.from_edges(5, [(0, 1), (0, 2), (0, 3), (0, 4)])
print(solve(graph1, Namespace()), "\n")
print(solve(graph2, Namespace()), "\n")
print(solve(graph3, Namespace()), "\n")
print(solve(graph4, Namespace()), "\n")
