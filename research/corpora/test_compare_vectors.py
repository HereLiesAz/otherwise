import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import compare_vectors as cv

HERE = Path(__file__).resolve().parent


def put(root, field, vectors):
    d = Path(root) / field if field else Path(root)
    d.mkdir(parents=True, exist_ok=True)
    (d / "vectors.jsonl").write_text("".join(json.dumps({"term": t, "context": c}) + "\n" for t, c in sorted(vectors.items())),
                                     encoding="utf-8")


class CompareTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.a, self.b = self.root / "a", self.root / "b"
        put(self.a, "science--physics", {"x": {"p": 1.0}, "y": {"p": 0.6, "q": 0.8}, "onlya": {"p": 1.0}})
        put(self.b, "science--physics", {"x": {"p": 1.0}, "y": {"p": 1.0}, "onlyb": {"p": 1.0}})

    def test_counts_cosine_overlap(self):
        r = cv.compare(self.a, self.b, k=1)
        f = r["fields"][0]
        self.assertEqual((f["terms_a"], f["terms_b"], f["terms_both"]), (3, 3, 2))
        self.assertAlmostEqual(f["jaccard"], 2 / 4)
        self.assertAlmostEqual(f["cosine"]["mean"], (1.0 + 0.6) / 2)
        self.assertEqual(f["cosine"]["share_below_0.5"], 0.0)
        self.assertEqual(f["only_a"], {"count": 1, "examples": ["onlya"]})
        self.assertEqual(f["only_b"]["examples"], ["onlyb"])
        self.assertAlmostEqual(f["top_k_overlap_mean"], 0.5)
        self.assertEqual(f["most_different"][0]["term"], "y")

    def test_global_layout(self):
        put(self.root / "ga", None, {"x": {"p": 1.0}})
        put(self.root / "gb", None, {"x": {"p": 1.0}, "z": {"q": 1.0}})
        r = cv.compare(self.root / "ga", self.root / "gb")
        self.assertEqual(r["fields"][0]["field"], cv.GLOBAL)
        self.assertEqual(r["overall"]["terms_both"], 1)

    def test_sources_check(self):
        derived = self.root / "derived"
        put(derived / "s1", "science--physics", {"x": {"p": 1.0}})
        put(derived / "s2", "science--physics", {"x": {"q": 1.0}})
        put(self.a, "science--physics", {"x": {"p": math.sqrt(.5), "q": math.sqrt(.5)}})
        r = cv.compare(self.a, self.b, sources=derived)
        s = r["fields"][0]["to_sources"]
        self.assertEqual(s["terms_checked"], 1)
        self.assertAlmostEqual(s["min_cosine"]["mean"], math.sqrt(.5), places=5)
        self.assertEqual(s["per_source_terms"], {"s1": 1, "s2": 1})

    def test_cli_deterministic_and_refuses(self):
        out1, out2 = self.root / "o1", self.root / "o2"
        for o in (out1, out2):
            r = subprocess.run([sys.executable, str(HERE / "compare_vectors.py"), str(self.a), str(self.b),
                                "--output", str(o)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
        for name in ("report.json", "report.md"):
            self.assertEqual((out1 / name).read_bytes(), (out2 / name).read_bytes())
        r = subprocess.run([sys.executable, str(HERE / "compare_vectors.py"), str(self.a), str(self.b),
                            "--output", str(out1)], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
