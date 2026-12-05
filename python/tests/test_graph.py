import math
import unittest

from _common import *  # noqa: F401,F403
from otherwise import (BisociativeGraph, ConceptNode, NodeRole, SynthesisMode, cosine_distance,
                                  synthesis_prompt)

R = NodeRole


def make_graph():
    g = BisociativeGraph()
    g.add_node(ConceptNode("loss", R.PROBLEM_TENSION, "human"))
    g.add_node(ConceptNode("hysteresis", R.DOMAIN_VEHICLE, "physics"))
    g.add_node(ConceptNode("insurance", R.DOMAIN_VEHICLE, "economics"))
    g.add_node(ConceptNode("mourning", R.DOMAIN_VEHICLE, "human"))
    g.add_node(ConceptNode("unrelated", R.DOMAIN_VEHICLE, "biology"))
    g.add_node(ConceptNode("irreversibility", R.MECHANISM_BRIDGE))
    for i in ["loss", "hysteresis", "insurance", "mourning"]:
        g.link_mechanism(i, "irreversibility")
    return g


class GraphTest(unittest.TestCase):
    def test_structural_constraints_and_rare_pair_ordering(self):
        g = make_graph()
        g.add_edge("insurance", "loss", 3.0)
        fresh = g.find_structural_gaps("loss", R.DOMAIN_VEHICLE)
        self.assertEqual(["hysteresis"], [x.node_b.id for x in fresh])
        self.assertEqual(["irreversibility"], fresh[0].shared_bridges)
        self.assertIsNone(fresh[0].semantic_distance)
        everything = g.find_structural_gaps("loss", R.DOMAIN_VEHICLE, max_cooccurrence=10.0)
        self.assertEqual(["hysteresis", "insurance"], [x.node_b.id for x in everything])
        self.assertEqual(3.0, everything[-1].observed_cooccurrence)
        self.assertGreater(everything[0].novelty_score, everything[-1].novelty_score)

    def test_actual_cosine_and_invalid_vectors(self):
        self.assertEqual(0.0, cosine_distance([1.0, 0.0], [1.0, 0.0]))
        self.assertEqual(1.0, cosine_distance([1.0, 0.0], [0.0, 1.0]))
        self.assertEqual(2.0, cosine_distance([1.0, 0.0], [-1.0, 0.0]))
        self.assertIsNone(cosine_distance([0.0], [1.0]))
        self.assertIsNone(cosine_distance([1.0], [1.0, 2.0]))
        self.assertIsNone(cosine_distance(None, [1.0]))
        self.assertIsNone(cosine_distance([math.nan], [1.0]))

    def test_ingestion_and_communities(self):
        g = BisociativeGraph()
        g.ingest_text("alpha beta gamma delta", window_size=3)
        self.assertEqual({"alpha", "beta", "gamma", "delta"}, {c.id for c in g.concepts()})
        gaps = g.find_structural_gaps("alpha", require_bridge=False, require_cross_domain=False)
        self.assertEqual(["delta"], [x.node_b.id for x in gaps])
        communities = g.detect_communities()
        self.assertEqual(communities, g.detect_communities())
        self.assertEqual(4, len(communities))

    def test_export_escapes_and_synthesis_keeps_distinct_contracts(self):
        g = make_graph()
        g.add_node(ConceptNode('x<&"'))
        self.assertIn("x&lt;&amp;&quot;", g.export_to_gexf())
        self.assertIn('label="mechanism"', g.export_to_gexf())
        gap = g.find_structural_gaps("loss", R.DOMAIN_VEHICLE)[0]
        self.assertIn("two interventions", synthesis_prompt(gap, SynthesisMode.PROBLEM_SOLVING))
        self.assertIn("litotes", synthesis_prompt(gap, SynthesisMode.RHETORICAL_REFRAME, "litotes"))
        self.assertIn("subtext", synthesis_prompt(gap, SynthesisMode.CREATIVE_WRITING))


if __name__ == "__main__":
    unittest.main()
