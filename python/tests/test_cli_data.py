import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from _common import *  # noqa: F401,F403
from otherwise import DataDir, DataFileNotFoundError
from otherwise._fmt import js_number, kotlin_double
from otherwise.cli import main


def run(argv, stdin=""):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err), mock.patch("sys.stdin", io.StringIO(stdin)):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class VectorsTest(unittest.TestCase):
    def test_no_vectors_leaves_the_cosine_column_empty(self):
        code, out, _ = run(["rank", "--library", "--anchors", "surge_then_lull", "--no-vectors", "--no-word-vectors", "--no-secondary"], "{}")
        self.assertEqual(0, code)
        self.assertTrue(out.strip())
        self.assertTrue(all(l.split("\t")[5] == "" for l in out.splitlines()))

    def test_data_root_without_vectors_warns_and_continues(self):
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(DataDir().path("library").parent, os.path.join(d, "core"))
            code, out, err = run(["--data", d, "rank", "--library", "--anchors", "surge_then_lull", "--no-word-vectors"], "{}")
        self.assertEqual(0, code, err)
        self.assertIn("no vectors/vectors.tsv", err)
        self.assertTrue(out.strip())

    def test_mixed_dimension_supplied_vectors_skip_the_bundled_ones(self):
        code, out, err = run(["rank", "--library", "--anchors", "surge_then_lull", "--no-word-vectors"],
                             json.dumps({"embeddings": ["surge_then_lull\t1,0"]}))
        self.assertEqual(0, code, err)
        self.assertIn("using the supplied embeddings only", err)

    def test_bundled_vectors_are_on_by_default(self):
        code, out, err = run(["rank", "--library", "--anchors", "surge_then_lull", "--no-secondary"], "{}")
        self.assertEqual(0, code)
        self.assertIn("bundled vectors cover", err)
        cols = [l.split("\t") for l in out.splitlines()]
        self.assertTrue(cols and all(c[5] != "" and 0 <= float(c[5]) <= 2 for c in cols))


class FormatTest(unittest.TestCase):
    def test_number_formats(self):
        self.assertEqual("0", js_number(0.0))
        self.assertEqual("1.8", js_number(1.8))
        self.assertEqual("1e-7", js_number(1e-7))
        self.assertEqual("1.0", kotlin_double(1.0))
        self.assertEqual("1.0E10", kotlin_double(1e10))
        self.assertEqual("0.4", kotlin_double(0.4))


class DataDirTest(unittest.TestCase):
    def test_missing_file_is_named(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(DataFileNotFoundError) as cm:
                DataDir(d).read("library")
        self.assertIn("core/library.tsv", str(cm.exception))

    def test_env_var_selects_the_directory(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"OTHERWISE_DATA": d}):
            self.assertEqual(d, str(DataDir().root))


class CliTest(unittest.TestCase):
    def test_intent_without_bundled_data(self):
        session = {
            "axes": ["tone\tdark|light"],
            "options": ["base\ttone=light", "dark\ttone=dark"],
            "comparisons": ["contrast\tbase\tdark\tyes"],
            "events": ["1\tBASELINE\tbase\t", "2\tDISSATISFIED\tbase\t"],
        }
        with tempfile.TemporaryDirectory() as d:
            code, out, err = run(["--data", d, "intent"], json.dumps(session))
            self.assertEqual(0, code, err)
            self.assertEqual("STATE\tbase\topen\tEXPLORE\t\nAXIS\ttone\tUNKNOWN\t\t0\nNEXT\tcontrast\ttone\t188722\t0\n", out)
            code, _, err = run(["--data", d, "intent"], "{}")
            self.assertEqual(1, code)
            self.assertIn("Expected axes, options, comparisons and events arrays", err)

    def test_prompt(self):
        code, out, _ = run(["prompt", "CREATIVE_WRITING", "surge_then_lull", "mast_seeding", "buffering|threshold"])
        self.assertEqual(0, code)
        self.assertIn("Anchor: surge_then_lull", out)
        self.assertIn("Lexical material", out)

    def test_prompt_image_premise_matches_the_golden(self):
        code, out, _ = run(["prompt", "IMAGE_PREMISE", "surge_then_lull", "mast_seeding", "buffering|synchronization|threshold"])
        self.assertEqual(0, code)
        self.assertEqual((FIXTURES / "prompt-image-premise-golden.txt").read_text(encoding="utf-8"), out)

    def test_prompt_rejects_unknown_mode(self):
        code, _, err = run(["prompt", "NOPE", "a", "b"])
        self.assertEqual(1, code)
        self.assertIn("MODE must be one of", err)

    def test_rank_library_with_anchor_and_swow(self):
        code, out, _ = run(["rank", "--library", "--anchors", "surge_then_lull", "--swow", "--remote-weight", "0.25"], "{}")
        self.assertEqual(0, code)
        first = out.splitlines()[0].split("\t")
        self.assertEqual(8, len(first))
        self.assertEqual("surge_then_lull", first[0])

    def test_rank_reports_bad_rows_and_missing_data(self):
        code, _, err = run(["rank", "--anchors", "x"], json.dumps({"rows": ["a\tDOMAIN_VEHICLE\td\t"]}))
        self.assertEqual(1, code)
        self.assertIn("not a PROBLEM_TENSION row", err)
        with tempfile.TemporaryDirectory() as d:
            code, _, err = run(["--data", d, "rank", "--library"], "{}")
        self.assertEqual(1, code)
        self.assertIn("library.tsv", err)


if __name__ == "__main__":
    unittest.main()
