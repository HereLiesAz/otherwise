"""Regressions for audited defects. Expected values are worked by hand, not read back from the engine."""
import json
import math
import tempfile
import unittest
from pathlib import Path

from _common import *  # noqa: F401,F403
from otherwise import AssociationIndex, PromptContext, SynthesisMode, parse_concept_rows, rank_associations
from otherwise.association import AssociationGraph
from test_cli_data import run

ROWS = ["m\tMECHANISM_BRIDGE\t\t", "t\tPROBLEM_TENSION\ta\tm",
        "v1\tDOMAIN_VEHICLE\tb\tm", "v2\tDOMAIN_VEHICLE\tc\tm", "v3\tDOMAIN_VEHICLE\td\tm"]
# unused pair 1.0 + different domain 0.5 + one shared mechanism 0.1
BASE = 1.6


def novelty(lines):
    return {l.split("\t")[1]: round(float(l.split("\t")[2]), 9) for l in lines}


class EdgeStrengthTest(unittest.TestCase):
    def test_strength_above_one_is_ignored_instead_of_looping(self):
        graph = AssociationGraph.parse("a\tb\t2\nb\tc\t1\nc\td\t0.5")
        self.assertIsNone(graph.path("a", "c"))
        self.assertAlmostEqual(math.log(2), graph.path("b", "d").cost)

    def test_a_file_of_counts_is_an_error(self):
        with self.assertRaises(ValueError):
            AssociationGraph.parse("wave\tb\t12")


class RemotenessTest(unittest.TestCase):
    def rank(self, costs, **kw):
        vehicles = [f"t\t{v}\t{c}" for v, c in costs.items()]
        return novelty(rank_associations(ROWS[:2 + len(costs)], [], remoteness=vehicles, remoteness_weight=0.25, **kw))

    def test_two_candidates_span_the_scale(self):
        self.assertEqual({"v1": BASE, "v2": BASE + 0.25}, self.rank({"v1": 1, "v2": 9}))

    def test_three_candidates_do_not_collapse_onto_the_median(self):
        self.assertEqual({"v1": BASE, "v2": BASE + 0.125, "v3": BASE + 0.25}, self.rank({"v1": 1, "v2": 5, "v3": 9}))

    def test_swow_is_not_counted_twice_with_one_vector_scored_pair(self):
        got = self.rank({"v1": 9, "v2": 1}, word_vectors=["t\t1,0", "v1\t0,1"])
        # cosine distance 1 adds 0.5; its SWOW cost may add nothing on top
        self.assertEqual({"v1": BASE + 0.5, "v2": BASE}, got)

    def test_weight_must_be_finite_and_nonnegative(self):
        for bad in (-1.0, math.nan, math.inf):
            with self.assertRaises(ValueError):
                rank_associations(ROWS[:3], [], remoteness_weight=bad)

    def test_a_concept_without_a_cue_word_is_looked_up_by_id(self):
        costs = AssociationIndex("wave\tforest\t0.5").costs("v1\tforest", ["wave\tPROBLEM_TENSION\ta\t", "v1\tDOMAIN_VEHICLE\tb\t"])
        self.assertEqual(["wave", "v1"], costs[0].split("\t")[:2])
        self.assertAlmostEqual(math.log(2), float(costs[0].split("\t")[2]))


class RowTest(unittest.TestCase):
    def test_self_bridge_and_undeclared_bridge_name_the_line(self):
        with self.assertRaisesRegex(ValueError, "line 1 .*references itself"):
            parse_concept_rows("m\tMECHANISM_BRIDGE\t\tm")
        with self.assertRaisesRegex(ValueError, "line 2 .*nope"):
            parse_concept_rows("m\tMECHANISM_BRIDGE\t\t\nt\tPROBLEM_TENSION\t\tnope")


class IdiomSlotTest(unittest.TestCase):
    def test_an_idiom_takes_one_slot_whatever_its_capitalisation(self):
        idioms = "\n".join(["Break the ice\tx\tm:0.9", "break the ice\ty\tm:0.8", "a\t\tm:0.7", "b\t\tm:0.6", "c\t\tm:0.5"])
        text = PromptContext(idioms=idioms).blocks(["m"], SynthesisMode.CREATIVE_WRITING)
        self.assertTrue(text.endswith('- m: "Break the ice" (x); "a"; "b"; "c"'), text)


class CliInputTest(unittest.TestCase):
    ARGS = ["rank", "--no-secondary"]

    def fails(self, stdin, *extra):
        code, out, err = run(self.ARGS + list(extra), stdin)
        self.assertEqual((1, ""), (code, out), err)
        self.assertTrue(err.strip().split("\n")[-1].startswith("otherwise: "), err)

    def test_malformed_input_is_one_line_not_a_traceback(self):
        for stdin in ("[]", '{"rows":5}', '{"rows":[1]}', '{"words":[1]}'):
            self.fails(stdin)
        with tempfile.TemporaryDirectory() as d:
            self.fails("{}", "--library", "--history", d)

    def test_comment_and_blank_rows_are_skipped(self):
        code, out, err = run(self.ARGS, json.dumps({"rows": ["# c", "", "t\tPROBLEM_TENSION\td\tm", "v\tDOMAIN_VEHICLE\te\tm"]}))
        self.assertEqual(0, code, err)
        self.assertEqual(["t", "v"], out.split("\t")[:2])

    def test_empty_anchors_and_prompt_arguments_are_rejected(self):
        for value in ("", ","):
            self.fails("{}", "--library", "--anchors", value)
        for argv in (["prompt", "CREATIVE_WRITING", "", ""], ["prompt", "CREATIVE_WRITING", "a", "b", "", "--idiom-min", "nan"]):
            self.assertEqual(1, run(argv)[0])

    def test_embedding_for_a_dropped_tension_is_ignored(self):
        rows = [ROWS[0], "t\tPROBLEM_TENSION\ta\tm", "u\tPROBLEM_TENSION\ta\tm", "v\tDOMAIN_VEHICLE\tb\tm"]
        stdin = json.dumps({"rows": rows, "embeddings": ["u\t1,0", "t\t1,0", "v\t0,1"]})
        code, out, err = run(self.ARGS + ["--anchors", "t"], stdin)
        self.assertEqual(0, code, err)
        self.assertEqual("t", out.split("\t")[0])

    def test_supplied_embeddings_are_not_mixed_with_bundled_ones(self):
        stdin = json.dumps({"embeddings": ["surge_then_lull\t" + ",".join(["1"] * 384)]})
        args = self.ARGS + ["--library", "--anchors", "surge_then_lull", "--no-word-vectors"]
        code, out, err = run(args, stdin)
        self.assertEqual(0, code, err)
        self.assertEqual({""}, {l.split("\t")[5] for l in out.splitlines()})
        kept = run(args + ["--keep-bundled-vectors"], stdin)[1]
        self.assertTrue(any(l.split("\t")[5] for l in kept.splitlines()))

    def test_without_swow_remoteness_is_unknown_not_fatal(self):
        with tempfile.TemporaryDirectory() as d:
            import shutil
            shutil.copytree(ROOT / "data", d, dirs_exist_ok=True, ignore=shutil.ignore_patterns("swow"))
            code, out, err = run(["--data", d, "rank", "--library", "--anchors", "surge_then_lull", "--swow",
                                  "--remote-weight", "0.25", "--no-secondary"], "{}")
        self.assertEqual(0, code, err)
        self.assertIn("remoteness is unknown", err)
        self.assertEqual({("", "")}, {tuple(l.split("\t")[6:8]) for l in out.splitlines()})


class EvidenceLimitTest(unittest.TestCase):
    def test_evidence_is_limited_to_the_top_pairs_by_default(self):
        from test_secondary import write_space
        with tempfile.TemporaryDirectory() as d:
            write_space(d, "papers", "science--physics", "title", {"wave": {"pulse": 1.0}})
            code, out, err = run(["rank", "--library", "--anchors", "surge_then_lull,bottleneck_jam", "--secondary", d], "{}")
            self.assertEqual(0, code, err)
            ranked, evidence = out.strip().split("\n#evidence\n")
            self.assertGreater(len(ranked.split("\n")), 20)
            self.assertEqual(20, len(evidence.split("\n")))
            every = run(["rank", "--library", "--anchors", "surge_then_lull,bottleneck_jam", "--secondary", d, "--secondary-pairs", "0"], "{}")[1]
            self.assertEqual(len(ranked.split("\n")), len(every.strip().split("\n#evidence\n")[1].split("\n")))


if __name__ == "__main__":
    unittest.main()
