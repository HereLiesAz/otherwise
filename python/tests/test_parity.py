"""Golden parity with the Kotlin jvmTests and the otherwise skill, on the real data files."""
import unittest

from _common import *  # noqa: F401,F403
from _common import DATA, fixture_lines
from otherwise import (AssociationIndex, ConceptNode, NodeRole, StructuralGap, SynthesisMode as M,
                                  build_graph, parse_concept_rows, rank_associations, synthesis_prompt)


class LibraryParityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = DATA.library_rows()

    def test_library_has_the_documented_shape(self):
        counts = {}
        for r in self.rows:
            role = r.split("\t")[1]
            counts[role] = counts.get(role, 0) + 1
        self.assertEqual(160, counts["MECHANISM_BRIDGE"])
        self.assertEqual(60, counts["PROBLEM_TENSION"])
        self.assertEqual(167, counts["DOMAIN_VEHICLE"])

    def test_ranking_matches_the_skill_runtime_golden(self):
        golden = [l.split("\t") for l in fixture_lines("library-golden.tsv")]
        graph = build_graph(self.rows)
        anchors = list(dict.fromkeys(g[0] for g in golden))
        actual = [gap for a in anchors
                  for gap in graph.find_structural_gaps(a, NodeRole.DOMAIN_VEHICLE, len(self.rows), float("inf"))]
        actual.sort(key=lambda g: (-g.novelty_score, g.node_a.id, g.node_b.id))
        self.assertEqual(len(golden), len(actual))
        for g, a in zip(golden, actual):
            self.assertEqual((g[0], g[1]), (a.node_a.id, a.node_b.id))
            self.assertLess(abs(float(g[2]) - a.novelty_score), 1e-9, f"novelty {g[0]} {g[1]}")
            self.assertEqual(g[4], "|".join(a.shared_bridges))

    def test_rank_associations_string_api_agrees_with_the_golden(self):
        golden = [l.split("\t") for l in fixture_lines("library-golden.tsv")]
        anchors = {g[0] for g in golden}
        rows = [r for r in self.rows if r.split("\t")[1] != "PROBLEM_TENSION" or r.split("\t")[0] in anchors]
        lines = [l.split("\t") for l in rank_associations(rows, [])]
        self.assertEqual([(g[0], g[1], g[4]) for g in golden], [(l[0], l[1], l[4]) for l in lines])


class SwowParityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = DATA.association_graph()
        cls.words = DATA.swow_words()

    def test_bundled_graph_has_the_documented_size(self):
        self.assertEqual(24_907, self.graph.size)

    def test_paths_match_the_skill(self):
        golden = [l.split("\t") for l in fixture_lines("swow-golden.tsv")]
        self.assertGreaterEqual(len(golden), 40)
        for g in golden:
            path = self.graph.path(self.words[g[0]], self.words[g[1]])
            if g[2] == "":
                self.assertIsNone(path, g)
                continue
            self.assertIsNotNone(path, g)
            self.assertEqual(int(g[2]), path.hops, g)
            self.assertLess(abs(float(g[3]) - path.cost), 1e-9, g)
            self.assertEqual(g[4], " > ".join(path.chain), g)

    def test_string_index_api(self):
        index = AssociationIndex(DATA.read("edges"))
        self.assertEqual(24_907, index.words)
        hops, cost, chain = index.path("wave", "forest").split("\t")
        self.assertEqual("wave > water > algae > green > forest", chain)
        self.assertEqual("", index.path("wave", "no-such-word"))
        self.assertTrue(index.near("wave", 3)[0].count("\t") == 1)


class PromptContextParityTest(unittest.TestCase):
    BRIDGES = ["buffering", "synchronization", "threshold"]

    def check(self, golden_file, mode, context, bridges=None):
        gap = StructuralGap(ConceptNode("surge_then_lull"), ConceptNode("mast_seeding"), 1.0, 0.0,
                            bridges or self.BRIDGES, None, True)
        golden = fixture_lines(golden_file, comments=True)
        actual = [l for l in synthesis_prompt(gap, mode, context=context).split("\n") if l.strip()]
        self.assertEqual(golden[:4], actual[:4])
        # Kotlin compares per-mechanism lines as sets (skill order differs); here they must also match exactly.
        self.assertEqual(set(golden[4:]), set(actual[4:]))
        return golden, actual

    def test_lexical_material_with_norms_matches_the_skill(self):
        self.check("prompt-with-norms-golden.txt", M.PROBLEM_SOLVING, DATA.prompt_context(definitions=False, norms=True, idioms=False))

    def test_lexical_material_without_norms_matches_the_skill(self):
        self.check("prompt-no-norms-golden.txt", M.CREATIVE_WRITING, DATA.prompt_context(definitions=False, idioms=False))

    def test_idioms_match_the_skill_for_the_writing_modes(self):
        _, actual = self.check("prompt-creative-idioms-golden.txt", M.CREATIVE_WRITING, DATA.prompt_context(definitions=False),
                               self.BRIDGES + ["friction"])
        self.assertTrue(any(l.startswith("Idioms (IdiomKB") for l in actual))

    def test_image_premise_matches_the_golden_file_and_carries_meanings_only(self):
        gap = StructuralGap(ConceptNode("surge_then_lull"), ConceptNode("mast_seeding"), 1.0, 0.0, self.BRIDGES, None, True)
        text = synthesis_prompt(gap, M.IMAGE_PREMISE, context=DATA.prompt_context())
        golden = (FIXTURES_DIR / "prompt-image-premise-golden.txt").read_text(encoding="utf-8").rstrip("\n")
        self.assertEqual(golden, text)
        self.assertNotIn("Lexical material", text)
        self.assertNotIn("Idioms", text)

    def test_exact_string_equality_with_the_golden_files(self):
        """Full-text equality. The skill lists per-mechanism lines in lexicon-file order while the gap keeps
        its own order (hence Kotlin's set comparison), so the blocks are built from bridges in lexicon order."""
        order = [l.split("\t")[0] for l in DATA.read("lexicon").split("\n") if l.strip() and not l.startswith("#")]
        cases = [("prompt-with-norms-golden.txt", M.PROBLEM_SOLVING, self.BRIDGES, DATA.prompt_context(definitions=False, norms=True, idioms=False)),
                 ("prompt-no-norms-golden.txt", M.CREATIVE_WRITING, self.BRIDGES, DATA.prompt_context(definitions=False, idioms=False)),
                 ("prompt-creative-idioms-golden.txt", M.CREATIVE_WRITING, self.BRIDGES + ["friction"], DATA.prompt_context(definitions=False))]
        for name, mode, bridges, ctx in cases:
            gap = StructuralGap(ConceptNode("surge_then_lull"), ConceptNode("mast_seeding"), 1.0, 0.0, bridges, None, True)
            header = synthesis_prompt(gap, mode)
            blocks = ctx.blocks(sorted(bridges, key=order.index), mode)
            golden = (FIXTURES_DIR / name).read_text(encoding="utf-8").rstrip("\n")
            self.assertEqual(golden, header + "\n" + blocks, name)

    def test_every_mechanism_has_a_definition_in_the_bundled_data(self):
        defined = {l.split("\t")[0] for l in DATA.read("definitions").split("\n") if l.strip() and not l.startswith("#")}
        library = {r.split("\t")[0] for r in DATA.library_rows() if r.split("\t")[1] == "MECHANISM_BRIDGE"}
        self.assertTrue(defined >= library, sorted(library - defined))


from _common import FIXTURES as FIXTURES_DIR  # noqa: E402

if __name__ == "__main__":
    unittest.main()
