"""SWOW-derived word vectors: golden cosines, parsing, per-pair fallback to the encoder embeddings, CLI."""
import json
import math
import subprocess
import sys
import unittest

from _common import *  # noqa: F401,F403
from _common import DATA, ROOT, fixture_lines
from otherwise import BisociativeGraph, ConceptNode, NodeRole as R, WordVectorIndex, WordVectors, rank_associations

TABLE = "# header\na\t3,4\nb\t3,4\nc\t-4,3\nzero\t0,0\n"


class WordVectorsTest(unittest.TestCase):
    def test_parse_cosine_and_unknowns(self):
        wv = WordVectors.parse(TABLE.replace("zero\t0,0\n", ""))
        self.assertEqual((3, 2), (wv.size, wv.dimension))
        self.assertAlmostEqual(1.0, wv.cosine("a", "B"), delta=1e-12)
        self.assertAlmostEqual(0.0, wv.cosine("a", "c"), delta=1e-12)
        self.assertIsNone(wv.cosine("a", "missing"))
        self.assertIn("A", wv)

    def test_rejects_malformed_tables(self):
        for bad in ("", "# only a comment\n", "a\t0,0\n", "a\t1,2\nb\t1,2,3\n", "a\t1.5,2\n", "a b\n"):
            with self.assertRaises(ValueError, msg=bad):
                WordVectors.parse(bad)

    def test_bundled_table_matches_the_numpy_golden(self):
        wv = DATA.word_vector_index()
        self.assertEqual((24_907, 128), (wv.words, wv.dimension))
        golden = [l.split("\t") for l in fixture_lines("word-vectors-golden.tsv")]
        self.assertGreaterEqual(len(golden), 35)
        for a, b, c in golden:
            self.assertAlmostEqual(float(c), wv.cosine(a, b), delta=1e-9, msg=f"{a} {b}")
        self.assertTrue(math.isnan(wv.cosine("zzzqx", "dog")))

    def test_rows_cover_concepts_with_a_cue_word_and_skip_bridges(self):
        rows = DATA.library_rows()
        out = DATA.word_vector_index().rows((ROOT / "data/core/swow-words.tsv").read_text(encoding="utf-8"), rows)
        ids = {l.split("\t")[0] for l in out}
        self.assertEqual(227, len(ids))
        self.assertTrue(all(r.split("\t")[1] != "MECHANISM_BRIDGE" for r in rows if r.split("\t")[0] in ids))


class FallbackTest(unittest.TestCase):
    def graph(self, word_vectors=True):
        g = BisociativeGraph()
        g.add_node(ConceptNode("t", R.PROBLEM_TENSION, "human", [1.0, 0.0], [1.0, 0.0, 0.0] if word_vectors else None))
        g.add_node(ConceptNode("both", R.DOMAIN_VEHICLE, "physics", [1.0, 0.0], [0.0, 1.0, 0.0] if word_vectors else None))
        g.add_node(ConceptNode("embed_only", R.DOMAIN_VEHICLE, "physics", [0.0, 1.0]))
        g.add_node(ConceptNode("bare", R.DOMAIN_VEHICLE, "physics"))
        g.add_node(ConceptNode("m", R.MECHANISM_BRIDGE))
        for i in ("t", "both", "embed_only", "bare"):
            g.link_mechanism(i, "m")
        return g

    def test_word_vectors_decide_a_pair_that_has_them_on_both_sides_and_embeddings_decide_the_rest(self):
        gaps = {g.node_b.id: g for g in self.graph().find_structural_gaps("t", R.DOMAIN_VEHICLE, 10)}
        self.assertAlmostEqual(1.0, gaps["both"].semantic_distance, delta=1e-12)      # word vectors: orthogonal
        self.assertAlmostEqual(1.0, gaps["embed_only"].semantic_distance, delta=1e-12)  # embeddings: orthogonal
        self.assertIsNone(gaps["bare"].semantic_distance)

    def test_without_word_vectors_the_embedding_distance_is_used_unchanged(self):
        gaps = {g.node_b.id: g for g in self.graph(False).find_structural_gaps("t", R.DOMAIN_VEHICLE, 10)}
        self.assertAlmostEqual(0.0, gaps["both"].semantic_distance, delta=1e-12)  # embeddings: identical
        self.assertAlmostEqual(1.0, gaps["embed_only"].semantic_distance, delta=1e-12)

    def test_rank_associations_validates_word_vector_rows(self):
        rows = ["t\tPROBLEM_TENSION\thuman\tm", "v\tDOMAIN_VEHICLE\tphysics\tm", "m\tMECHANISM_BRIDGE\t\t"]
        for bad in (["nope\t1,2"], ["t\t1,2", "t\t1,2"], ["t\t0,0"], ["t\t1,2", "v\t1,2,3"], ["t\tx"]):
            with self.assertRaises(ValueError, msg=bad):
                rank_associations(rows, [], [], [], 0.0, bad)
        line = rank_associations(rows, [], [], [], 0.0, ["t\t1,0", "v\t0,1"])[0].split("\t")
        self.assertEqual("1", line[5])


class RankingGoldenTest(unittest.TestCase):
    def test_ranking_with_word_vectors_matches_the_recorded_golden(self):
        golden = [l.split("\t") for l in fixture_lines("word-vectors-ranking-golden.tsv")]
        anchors = list(dict.fromkeys(g[0] for g in golden))
        rows = [r for r in DATA.library_rows() if r.split("\t")[1] != "PROBLEM_TENSION" or r.split("\t")[0] in anchors]
        wv = DATA.word_vector_index().rows((ROOT / "data/core/swow-words.tsv").read_text(encoding="utf-8"), rows)
        ranked = [l.split("\t") for l in rank_associations(rows, [], [], [], 0.0, wv)]
        for a in anchors:
            top = [l for l in ranked if l[0] == a][:8]
            want = [g for g in golden if g[0] == a]
            self.assertEqual([(g[1]) for g in want], [l[1] for l in top])
            for g, l in zip(want, top):
                self.assertAlmostEqual(float(g[2]), float(l[2]), delta=1e-9)
                self.assertAlmostEqual(float(g[3]), float(l[5]), delta=1e-9)


class RemoteGoldenTest(unittest.TestCase):
    def test_remoteness_counts_swow_once_and_matches_the_recorded_golden(self):
        golden = [l.split("\t") for l in fixture_lines("word-vectors-remote-golden.tsv")]
        anchors = list(dict.fromkeys(g[0] for g in golden))
        rows = [r for r in DATA.library_rows() if r.split("\t")[1] != "PROBLEM_TENSION" or r.split("\t")[0] in anchors]
        words = (ROOT / "data/core/swow-words.tsv").read_text(encoding="utf-8")
        wv = DATA.word_vector_index().rows(words, rows)
        costs = DATA.association_index().costs(words, rows)
        ranked = [l.split("\t") for l in rank_associations(rows, [], [], costs, 0.25, wv)]
        plain = {(l[0], l[1]): float(l[2]) for l in rank_associations(rows, [], [], [], 0.0, wv) for l in [l.split("\t")]}
        for a in anchors:
            top = [l for l in ranked if l[0] == a][:8]
            want = [g for g in golden if g[0] == a]
            self.assertEqual([g[1] for g in want], [l[1] for l in top])
            for g, l in zip(want, top):
                self.assertAlmostEqual(float(g[2]), float(l[2]), delta=1e-9)
                self.assertAlmostEqual(float(g[3]), float(l[2]) - plain[(l[0], l[1])], delta=1e-9)
        bonuses = [float(l[2]) - plain[(l[0], l[1])] for l in ranked]
        self.assertTrue(all(b >= -1e-12 for b in bonuses))
        self.assertLessEqual(max(bonuses), 0.25 + 1e-12)

    def test_residual_only_applies_to_pairs_scored_by_word_vectors(self):
        g = BisociativeGraph()
        g.add_node(ConceptNode("t", R.PROBLEM_TENSION, "h", None, [1.0, 0.0]))
        for i in range(11):
            g.add_node(ConceptNode(f"s{i}", R.DOMAIN_VEHICLE, "p", None, [1.0 - i / 10, i / 10]))  # scored by word vectors
            g.add_node(ConceptNode(f"e{i}", R.DOMAIN_VEHICLE, "p"))                               # no word vector: SWOW not yet counted
        g.add_node(ConceptNode("m", R.MECHANISM_BRIDGE))
        for n in g.concepts():
            if n.role != R.MECHANISM_BRIDGE:
                g.link_mechanism(n.id, "m")
        for i in range(11):
            g.set_associative_cost("t", f"s{i}", float(i))
            g.set_associative_cost("t", f"e{i}", float(i))
        base = {x.node_b.id: x.novelty_score for x in g.find_structural_gaps("t", R.DOMAIN_VEHICLE, 50)}
        gaps = {x.node_b.id: x.novelty_score for x in g.find_structural_gaps("t", R.DOMAIN_VEHICLE, 50, remoteness_weight=0.25)}
        bonus = lambda i: gaps[i] - base[i]
        self.assertAlmostEqual(0.25, bonus("e10"), delta=1e-12)  # full bonus where the vectors did not already show it
        self.assertAlmostEqual(0.0, bonus("s10"), delta=1e-12)   # the vectors already put it at the far end
        self.assertTrue(all(bonus(f"s{i}") <= bonus(f"e{i}") + 1e-12 for i in range(11)))


class CliTest(unittest.TestCase):
    def run_cli(self, *args, stdin=None):
        p = subprocess.run([sys.executable, "-m", "otherwise", "--data", str(ROOT / "data"), "rank", "--library", *args],
                           input=json.dumps(stdin or {}), capture_output=True, text=True, cwd=ROOT / "python")
        self.assertEqual(0, p.returncode, p.stderr)
        return [l.split("\t") for l in p.stdout.splitlines()]

    def test_word_vectors_are_on_by_default_and_the_off_flag_restores_minilm_only(self):
        default = self.run_cli("--anchors", "surge_then_lull")
        off = self.run_cli("--anchors", "surge_then_lull", "--no-word-vectors")
        self.assertEqual(default, self.run_cli("--anchors", "surge_then_lull", "--word-vectors"))
        self.assertEqual(len(default), len(off))
        self.assertNotEqual([l[5] for l in default], [l[5] for l in off])
        gold = {g[1]: g for g in (x.split("\t") for x in fixture_lines("word-vectors-ranking-golden.tsv")) if g[0] == "surge_then_lull"}
        top = default[0]
        self.assertAlmostEqual(float(gold[top[1]][3]), float(top[5]), delta=1e-9)
        self.assertAlmostEqual(float(gold[top[1]][2]), float(top[2]), delta=1e-9)

    def test_no_vectors_alone_keeps_word_vector_distances(self):
        rows = self.run_cli("--anchors", "surge_then_lull", "--no-vectors")
        self.assertTrue(all(c[5] != "" for c in rows))
        self.assertEqual(self.run_cli("--anchors", "surge_then_lull", "--no-vectors", "--no-word-vectors")[0][5], "")


if __name__ == "__main__":
    unittest.main()
