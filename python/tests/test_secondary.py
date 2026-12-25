import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from _common import *  # noqa: F401,F403
from otherwise import SecondaryGraph
from otherwise.cli import main
from otherwise.data import DataDir
from otherwise.secondary import terms_for

REAL = ROOT / "research" / "corpora" / "derived"


def write_space(root, collection, field, kind, vectors, nodes=None):
    directory = Path(root) / collection / field
    directory.mkdir(parents=True)
    (Path(root) / collection / "graph-manifest.json").write_text(json.dumps({"record_kind": kind}))
    names = nodes or sorted(vectors)
    (directory / "nodes.tsv").write_text("term\tdocument_frequency\tbalanced_rate\n" +
                                         "".join(f"{t}\t3\t0.25000000\n" for t in names))
    (directory / "vectors.jsonl").write_text("".join(json.dumps({"term": t, "context": vectors.get(t, {})}) + "\n" for t in names))


class SecondaryGraphTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.tmp.name
        write_space(root, "papers", "science--physics", "title",
                    {"wave": {"pulse": 0.8, "field": 0.6}, "echo": {"pulse": 0.6, "field": 0.8}, "rock": {"stone": 1.0}})
        write_space(root, "essays", "science--physics", "full_text", {"wave": {"pulse": 1.0}, "echo": {"pulse": 1.0}})
        write_space(root, "music", "creative--music", "title", {"wave": {"beat": 1.0}, "echo": {"beat": 1.0}})
        write_space(root, "bench", "benchmark--crossbee", "title", {"wave": {"x": 1.0}, "echo": {"x": 1.0}})

    def tearDown(self):
        self.tmp.cleanup()

    def test_benchmark_fields_are_excluded_by_default(self):
        graph = SecondaryGraph(self.tmp.name)
        self.assertEqual(["creative--music", "science--physics"], graph.fields())
        self.assertIn("benchmark--crossbee", SecondaryGraph(self.tmp.name, exclude=()).fields())

    def test_evidence_is_grouped_by_field_and_source_and_normalized(self):
        found = SecondaryGraph(self.tmp.name).evidence("  WAVE ", limit=1)
        self.assertEqual(["creative--music", "science--physics"], list(found))
        physics = found["science--physics"]
        self.assertEqual({"papers", "essays"}, {e["collection"] for e in physics})
        papers = next(e for e in physics if e["collection"] == "papers")
        self.assertEqual("title", papers["record_kind"])
        self.assertEqual(3, papers["document_frequency"])
        self.assertEqual([{"term": "pulse", "weight": 0.8}], papers["context"])
        self.assertEqual("echo", papers["similar"][0]["term"])
        self.assertEqual({}, SecondaryGraph(self.tmp.name).evidence("missing"))

    def test_limit_applies_per_field_not_per_corpus_size(self):
        with tempfile.TemporaryDirectory() as d:
            write_space(d, "big", "science--physics", "title", {"wave": {f"t{i}": 1.0 - i / 100 for i in range(9)}})
            write_space(d, "small", "creative--music", "title", {"wave": {f"t{i}": 1.0 - i / 100 for i in range(3)}})
            found = SecondaryGraph(d).evidence("wave", limit=2)
            self.assertEqual({"science--physics": 2, "creative--music": 2}, {f: len(e[0]["context"]) for f, e in found.items()})
        found = SecondaryGraph(self.tmp.name).evidence("wave", limit=0)
        self.assertTrue(all(e["context"] == [] and e["similar"] == [] for es in found.values() for e in es))
        with self.assertRaises(ValueError):
            SecondaryGraph(self.tmp.name).evidence("wave", limit=-1)

    def test_bridge_stays_within_one_space(self):
        found = SecondaryGraph(self.tmp.name).bridge("wave", "echo")
        self.assertEqual({"creative--music", "science--physics"}, set(found))
        papers = next(e for e in found["science--physics"] if e["collection"] == "papers")
        self.assertEqual(["field", "pulse"], [t["term"] for t in papers["shared_context"]])  # tie at 0.6 sorts by term
        with tempfile.TemporaryDirectory() as d:  # both terms exist, but never in the same space
            write_space(d, "papers", "science--physics", "title", {"wave": {"pulse": 1.0}})
            write_space(d, "essays", "science--physics", "title", {"echo": {"pulse": 1.0}})
            self.assertEqual({}, SecondaryGraph(d).bridge("wave", "echo"))

    def test_empty_directory_is_an_error(self):
        with tempfile.TemporaryDirectory() as empty, self.assertRaises(FileNotFoundError):
            SecondaryGraph(empty)

    def test_terms_for_prefers_word_then_spelled_id(self):
        self.assertEqual(["tide", "high tide"], terms_for("high_tide", {"high_tide": "Tide"}))
        self.assertEqual(["high tide"], terms_for("high_tide"))


def run(argv, stdin="{}"):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err), mock.patch("sys.stdin", io.StringIO(stdin)):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class SecondaryCliTest(unittest.TestCase):
    def test_secondary_command_and_bridge(self):
        with tempfile.TemporaryDirectory() as d:
            write_space(d, "papers", "science--physics", "title", {"wave": {"pulse": 1.0}, "echo": {"pulse": 1.0}})
            code, out, _ = run(["secondary", d, "wave"])
            self.assertEqual(0, code)
            self.assertIn("science--physics", json.loads(out)["wave"])
            code, out, _ = run(["secondary", d, "wave", "echo", "--bridge"])
            self.assertEqual("pulse", json.loads(out)["science--physics"][0]["shared_context"][0]["term"])
            code, _, err = run(["secondary", d, "wave", "--bridge"])
            self.assertEqual(1, code)
            self.assertIn("exactly two", err)

    def test_evidence_is_a_second_section_and_ranks_are_unchanged(self):
        base = ["rank", "--library", "--anchors", "surge_then_lull", "--no-vectors", "--no-word-vectors"]
        with tempfile.TemporaryDirectory() as d:
            write_space(d, "papers", "science--physics", "title", {"surge": {"pulse": 1.0}, "lull": {"pulse": 1.0}})
            target = Path(d) / "evidence.json"
            _, plain, _ = run(base + ["--no-secondary"])
            self.assertNotIn("#evidence", plain)
            code, extra, err = run(base + ["--secondary", d, "--secondary-json", str(target)])
            self.assertEqual(0, code, err)
            ranked, _, section = extra.partition("\n#evidence\n")
            self.assertEqual(plain.rstrip("\n"), ranked)
            pairs = [json.loads(line) for line in section.splitlines()]
            self.assertEqual(len(plain.splitlines()), len(pairs))
            self.assertIn("anchor_evidence", pairs[0])
            self.assertEqual(pairs, json.loads(target.read_text()))
            code, _, err = run(base + ["--no-secondary", "--secondary-json", str(target)])
            self.assertEqual(1, code)
            self.assertIn("--secondary-json", err)

    @unittest.skipUnless(REAL.is_dir(), "research graphs not present")
    def test_bundled_evidence_is_found_without_any_flag(self):
        base = ["rank", "--library", "--anchors", "surge_then_lull", "--no-vectors", "--no-word-vectors"]
        code, out, err = run(base)
        self.assertEqual(0, code, err)
        self.assertIn("\n#evidence\n", out)
        with tempfile.TemporaryDirectory() as d:  # an explicit data root is exclusive: no silent fallback to the repository's evidence
            self.assertIsNone(DataDir(d).evidence_dir())
            (Path(d) / "evidence").mkdir()
            self.assertEqual(Path(d) / "evidence", DataDir(d).evidence_dir())

    @unittest.skipUnless(REAL.is_dir(), "research graphs not present")
    def test_materialized_graphs_load_and_exclude_benchmarks(self):
        graph = SecondaryGraph(REAL)
        self.assertNotIn("benchmark--crossbee", graph.fields())
        self.assertNotIn("creative--archives_and_libraries", graph.fields())
        self.assertIn("science--physics", graph.fields())


if __name__ == "__main__":
    unittest.main()


class SupersededTest(unittest.TestCase):
    """Regression: a run listed in derived-superseded.txt is not loaded next to its replacement."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.derived = Path(self.tmp.name) / "derived"
        write_space(self.derived, "run-r1", "science--physics", "title", {"wave": {"old": 1.0}})
        write_space(self.derived, "run-r2", "science--physics", "title", {"wave": {"new": 1.0}})
        (Path(self.tmp.name) / "derived-superseded.txt").write_text("# retired\nrun-r1\n")

    def tearDown(self):
        self.tmp.cleanup()

    def collections(self, **kw):
        return sorted(s.collection for s in SecondaryGraph(self.derived, **kw).spaces)

    def test_listed_run_is_skipped_beside_derived(self):
        self.assertEqual(["run-r2"], self.collections())

    def test_empty_list_loads_everything(self):
        self.assertEqual(["run-r1", "run-r2"], self.collections(superseded=()))

    def test_other_directory_names_read_no_list(self):
        other = Path(self.tmp.name) / "evidence"
        derived_copy = self.derived.rename(other)
        self.assertEqual(["run-r1", "run-r2"], sorted(s.collection for s in SecondaryGraph(derived_copy).spaces))
