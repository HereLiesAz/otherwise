import math
import unittest

from _common import *  # noqa: F401,F403
from otherwise import BisociativeGraph, ConceptNode, NodeRole as R

COSTS = {f"v{i}": float(i) for i in range(11)}


def graph(with_costs=True):
    g = BisociativeGraph()
    g.add_node(ConceptNode("t", R.PROBLEM_TENSION, "human"))
    for v in list(COSTS) + ["unknown"]:
        g.add_node(ConceptNode(v, R.DOMAIN_VEHICLE, "physics"))
    g.add_node(ConceptNode("m", R.MECHANISM_BRIDGE))
    for i in list(COSTS) + ["t", "unknown"]:
        g.link_mechanism(i, "m")
    if with_costs:
        for v, c in COSTS.items():
            g.set_associative_cost("t", v, c)
    return g


class RemotenessTest(unittest.TestCase):
    def test_weight_zero_leaves_scores_exactly_as_before(self):
        plain = graph(False).find_structural_gaps("t", R.DOMAIN_VEHICLE, 20)
        with_costs = graph().find_structural_gaps("t", R.DOMAIN_VEHICLE, 20)
        self.assertEqual({g.node_b.id: g.novelty_score for g in plain}, {g.node_b.id: g.novelty_score for g in with_costs})
        self.assertEqual(sorted(COSTS.values()), sorted(g.associative_cost for g in with_costs if g.associative_cost is not None))

    def test_positive_weight_favors_remote_pairs_and_never_invents_missing_costs(self):
        base = {g.node_b.id: g for g in graph(False).find_structural_gaps("t", R.DOMAIN_VEHICLE, 20)}
        gaps = {g.node_b.id: g for g in graph().find_structural_gaps("t", R.DOMAIN_VEHICLE, 20, remoteness_weight=0.25)}
        self.assertEqual(base["unknown"].novelty_score, gaps["unknown"].novelty_score)
        self.assertIsNone(gaps["unknown"].associative_cost)
        self.assertGreater(gaps["v9"].novelty_score, gaps["v5"].novelty_score)
        self.assertGreater(gaps["v5"].novelty_score, gaps["v1"].novelty_score)

        def bonus(i):
            return gaps[i].novelty_score - base[i].novelty_score
        self.assertAlmostEqual(0.0, bonus("v0"), delta=1e-12)
        self.assertAlmostEqual(0.125, bonus("v5"), delta=1e-12)
        self.assertAlmostEqual(0.25, bonus("v10"), delta=1e-12)

    def test_rejects_costs_for_unknown_concepts_or_non_finite_values(self):
        g = graph()
        with self.assertRaises(ValueError):
            g.set_associative_cost("t", "nope", 1.0)
        with self.assertRaises(ValueError):
            g.set_associative_cost("t", "v1", math.nan)


if __name__ == "__main__":
    unittest.main()
