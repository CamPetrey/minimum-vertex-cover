# Quick checks to test the functionality of verifier.
import sys
from pathlib import Path

# Allow running this file directly from any working directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from course.common.graph import Graph
from mvc.algorithms.verifier import is_vertex_cover

graph = Graph.from_edges(6, [(0, 1), (1, 3), (2, 3), (4, 5)])

assert is_vertex_cover(graph, [0, 3, 5], 3) is True
assert is_vertex_cover(graph, [0, 3], 3) is False
assert is_vertex_cover(graph, [0, 3, 5], 2) is False
assert is_vertex_cover(graph, [0, 3, 5, 6], 4) is False

print("All tests passed!")
