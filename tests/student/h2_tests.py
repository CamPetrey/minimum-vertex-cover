import sys
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from course.common.graph import Graph
from mvc.algorithms import heuristic2
from mvc.gnn.model import cover_from_scores


class ScoreSwapTests(unittest.TestCase):
    def test_ranked_swaps_keep_best_completed_cover_on_timeout(self):
        graph = Graph.from_edges(
            7,
            [
                (0, 1),
                (0, 2),
                (0, 5),
                (1, 6),
                (2, 3),
                (2, 4),
                (2, 5),
                (3, 4),
                (3, 5),
                (4, 5),
                (5, 6),
            ],
        )
        original_scores = [30, 10, 50, 10, 20, 40, 60]
        scores = original_scores.copy()
        # Vertices 1 and 3 tie for first. Skip their equal-score pair, then
        # finish all of vertex 1's pairs before moving to vertex 3.
        expected_pairs = [(1, 4), (1, 0), (1, 5), (1, 2), (1, 6), (3, 4), (3, 0)]
        expected_scores = []
        for left, right in expected_pairs:
            swapped = original_scores.copy()
            swapped[left], swapped[right] = (
                original_scores[right],
                original_scores[left],
            )
            expected_scores.append(swapped)

        observed_scores = []

        def construct(instance, candidate_scores, **kwargs):
            observed_scores.append(list(candidate_scores))
            if len(observed_scores) == 2 + len(expected_pairs):
                raise TimeoutError
            return cover_from_scores(instance, candidate_scores, **kwargs)

        with (
            patch.object(heuristic2, "frozen_model", return_value=None),
            patch.object(heuristic2, "score_vertices", return_value=scores),
            patch.object(heuristic2, "cover_from_scores", side_effect=construct),
        ):
            solution, statistics = heuristic2.solve(
                graph,
                Namespace(time_budget=10),
                max_attempts=20,
                record_choices=True,
                profile_attempts=True,
            )

        self.assertEqual(observed_scores[0], [graph.degree(v) for v in range(7)])
        self.assertEqual(observed_scores[1], original_scores)
        self.assertEqual(observed_scores[2:], expected_scores)
        self.assertEqual(scores, original_scores)
        self.assertEqual(statistics["gnn_removal_order"], [1, 3])
        self.assertEqual(statistics["attempt_sizes"], [5, 5, 5, 4, 4, 5, 4, 5])
        self.assertEqual(statistics["attempts"], 8)
        self.assertEqual(solution, {"size": 4, "vertices": [1, 2, 4, 5]})

    def test_stops_after_exhausting_unequal_pairs(self):
        graph = Graph.from_edges(3, [(0, 1), (0, 2), (1, 2)])
        with (
            patch.object(heuristic2, "frozen_model", return_value=None),
            patch.object(heuristic2, "score_vertices", return_value=[0, 1, 0]),
        ):
            solution, statistics = heuristic2.solve(
                graph, Namespace(time_budget=10), max_attempts=32, profile_attempts=True
            )
        self.assertEqual(solution["size"], 2)
        self.assertEqual(statistics["attempts"], 4)
        self.assertEqual(statistics["attempt_sizes"], [2, 2, 2, 2])

    def test_matching_certificate_stops_retries(self):
        graph = Graph.from_edges(2, [(0, 1)])
        with (
            patch.object(heuristic2, "frozen_model", return_value=None),
            patch.object(heuristic2, "score_vertices", return_value=[1, 0]),
        ):
            solution, statistics = heuristic2.solve(
                graph, Namespace(time_budget=10), max_attempts=20, profile_attempts=True
            )
        self.assertEqual(solution["size"], statistics["matching_lower_bound"])
        self.assertEqual(statistics["attempts"], 2)


if __name__ == "__main__":
    unittest.main()
