import math
import unittest

from _common import *  # noqa: F401,F403
from otherwise import AssociationGraph, association_costs


class AssociationGraphTest(unittest.TestCase):
    # a-b 0.5, b-c 0.5, a-c 0.1, c-d 0.2 (stored c->d only: associations count both ways)
    EDGES = "cue\tresponse\tstrength_r123\tstrength_r1\na\tb\t0.5\t0.4\nb\tc\t0.5\t0.4\na\tc\t0.1\t0.1\nc\td\t0.2\t0.1\nz\tz2\t0.9\t0.9\n"

    def setUp(self):
        self.graph = AssociationGraph.parse(self.EDGES)

    def test_cheapest_chain_beats_the_direct_weak_edge(self):
        path = self.graph.path("a", "c")
        self.assertEqual(["a", "b", "c"], path.chain)
        self.assertEqual(2, path.hops)
        self.assertLess(abs(path.cost - (-math.log(0.5) * 2)), 1e-12)

    def test_associations_count_both_ways_and_unreachable_is_none(self):
        self.assertEqual(["d", "c", "b", "a"], self.graph.path("D", "a").chain)
        self.assertIsNone(self.graph.path("a", "z"))
        self.assertIsNone(self.graph.path("a", "missing"))
        self.assertNotIn("missing", self.graph)
        self.assertIn("D", self.graph)

    def test_costs_from_matches_path_costs(self):
        costs = self.graph.costs_from("a")
        self.assertLess(abs(costs["d"] - self.graph.path("a", "d").cost), 1e-12)
        self.assertNotIn("z", costs)

    def test_near_lists_strongest_first_and_cosine_uses_response_vectors(self):
        self.assertEqual(["b", "c"], [w for w, _ in self.graph.near("a", 5)])
        self.assertEqual(0.5, self.graph.direct("a", "b"))
        self.assertEqual(0.0, self.graph.direct("b", "a"))
        self.assertIsNone(self.graph.response_cosine("a", "d"))
        self.assertGreater(self.graph.response_cosine("a", "a"), 0.999)

    def test_costs_only_for_pairs_with_known_words_and_paths(self):
        rows = ["t\tPROBLEM_TENSION\tg\t", "v1\tDOMAIN_VEHICLE\tx\t", "v2\tDOMAIN_VEHICLE\tx\t", "v3\tDOMAIN_VEHICLE\tx\t"]
        out = association_costs(self.graph, "t\ta\nv1\tc\nv2\tz\n", rows)
        self.assertEqual(1, len(out))
        self.assertTrue(out[0].startswith("t\tv1\t"))

    def test_malformed_input_is_rejected(self):
        with self.assertRaises(ValueError):
            AssociationGraph.parse("cue\tresponse\tstrength\n")


if __name__ == "__main__":
    unittest.main()
