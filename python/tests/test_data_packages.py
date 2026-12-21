"""Regression: SWOW ships inside the one data package per registry (no separate -swow package) with all license texts."""
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class DataPackages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, str(ROOT / "scripts" / "build_data_packages.py")], check=True, capture_output=True)

    def test_two_packages_only(self):
        self.assertEqual(sorted(p.name for p in (ROOT / "dist" / "npm").iterdir()), ["otherwise-data"])
        self.assertEqual(sorted(p.name for p in (ROOT / "dist" / "python").iterdir()), ["otherwise-engine-data"])

    def test_swow_and_licenses_inside(self):
        npm = ROOT / "dist" / "npm" / "otherwise-data"
        py = ROOT / "dist" / "python" / "otherwise-engine-data" / "otherwise_data"
        for base in (npm, py):
            self.assertTrue((base / "swow" / "edges.tsv").is_file())
            self.assertTrue((base / "swow" / "word-vectors.tsv").is_file())
            self.assertTrue((base / "idioms" / "idioms.tsv").is_file())
            self.assertTrue((base / "NOTICE.md").is_file())
            for name in ("CC-BY-4.0", "CC-BY-SA-4.0", "CC-BY-NC-ND-3.0"):
                self.assertTrue((base / f"LICENSE-{name}.txt").is_file(), name)

    def test_engine_depends_only_on_the_one_data_package(self):
        self.assertNotIn("swow", (ROOT / "js" / "package.json").read_text().split('"dependencies"')[1])
        pyproject = (ROOT / "python" / "pyproject.toml").read_text()
        self.assertIn('dependencies = ["otherwise-engine-data==', pyproject)
        self.assertNotIn("data-swow", pyproject)


if __name__ == "__main__":
    unittest.main()


class SupersededNotShipped(unittest.TestCase):
    """Regression: the packages carry no run that derived-superseded.txt retires."""

    def test_evidence_has_no_superseded_run(self):
        lines = (ROOT / "research" / "corpora" / "derived-superseded.txt").read_text(encoding="utf-8").splitlines()
        retired = {l.strip() for l in lines if l.strip() and not l.lstrip().startswith("#")}
        self.assertTrue(retired)
        subprocess.run([sys.executable, str(ROOT / "scripts" / "build_data_packages.py")], check=True, capture_output=True)
        for evidence in ((ROOT / "dist" / "npm" / "otherwise-data" / "evidence"),
                         (ROOT / "dist" / "python" / "otherwise-engine-data" / "otherwise_data" / "evidence")):
            shipped = {p.name for p in evidence.iterdir()}
            self.assertEqual(set(), shipped & retired)
            self.assertIn("ai-wayback-2026-12-r3", shipped)
