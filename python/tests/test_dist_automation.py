"""Regression: dist/ artifacts are tracked normally (never force-added) and the rebuild workflow cannot loop."""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = (ROOT / ".github" / "workflows" / "build-dist.yml").read_text()


def ignored(path):
    return subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT).returncode == 0


TRACKER = "central-run-tracker" in WORKFLOW  # the central sync replaces the file with a tracker; the source lives in HereLiesAz/workflows


class DistAutomation(unittest.TestCase):
    def test_artifacts_are_not_ignored(self):
        self.assertFalse(ignored("dist/otherwise.skill"))
        self.assertFalse(ignored("dist/otherwise-9.9.9.azp"))

    def test_generated_packages_stay_ignored(self):
        self.assertTrue(ignored("dist/npm/otherwise-data/package.json"))
        self.assertTrue(ignored("dist/python/otherwise-engine-data/pyproject.toml"))
        self.assertTrue(ignored("otherwise.skill"))

    @unittest.skipIf(TRACKER, "workflow is a central tracker")
    def test_workflow_cannot_retrigger_itself(self):
        paths = re.search(r"paths:\n((?:\s+- .*\n)+)", WORKFLOW).group(1)
        self.assertNotIn("dist/", paths)
        self.assertIn("[skip ci]", WORKFLOW)
        self.assertIn("github.actor != 'github-actions[bot]'", WORKFLOW)
        self.assertNotIn("--force", WORKFLOW)

    @unittest.skipIf(TRACKER, "workflow is a central tracker")
    def test_only_commit_job_can_write(self):
        grants = re.findall(r"^      contents: write$", WORKFLOW, re.M)
        self.assertEqual(len(grants), 1)
        self.assertLess(WORKFLOW.index("\n  commit:"), WORKFLOW.index("      contents: write"))

    def test_azp_build_drops_stale_versions(self):
        source = (ROOT / "azp" / "build.js").read_text()
        self.assertIn("rmSync", source)
        self.assertLess(source.index("rmSync"), source.index("writeFileSync(out"))

    def test_skill_archive_is_deterministic(self):
        source = (ROOT / "scripts" / "build_skill.py").read_text()
        self.assertIn("date_time=(1980, 1, 1, 0, 0, 0)", source)


if __name__ == "__main__":
    unittest.main()
