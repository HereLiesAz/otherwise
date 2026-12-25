"""Release safety: the tag gate, the package size guard, and the dist rebuild tracker's loop guard."""
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_data_packages  # noqa: E402
import release_gate  # noqa: E402


class ReleaseTests(unittest.TestCase):
    def test_versions_agree_today(self):
        release_gate.check_tag(env={})

    def test_a_tag_must_match_every_version(self):
        found = {"version.properties": "1.2.3", "js/package.json": "1.2.3"}
        release_gate.check_tag({"TARGET_REF_TYPE": "tag", "TARGET_REF_NAME": "v1.2.3"}, found)
        for env in ({"TARGET_REF_TYPE": "tag", "TARGET_REF_NAME": "v1.2.4"}, {"GITHUB_REF_TYPE": "tag", "GITHUB_REF_NAME": "v1.2.2"}):
            with self.assertRaises(SystemExit):
                release_gate.check_tag(env, found)
        with self.assertRaises(SystemExit):
            release_gate.check_tag({}, {**found, "js/package.json": "1.2.2"})

    def test_an_oversized_package_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "f").write_bytes(bytes(range(256)) * 100)
            self.assertGreater(build_data_packages.check_size(Path(tmp)), 0)
            with self.assertRaises(SystemExit):
                build_data_packages.check_size(Path(tmp), limit=10)

    def test_dist_rebuild_cannot_retrigger_itself_and_cannot_write_from_here(self):
        workflow = (ROOT / ".github" / "workflows" / "build-dist.yml").read_text(encoding="utf-8")
        paths = re.search(r"paths:\n((?:\s+- .*\n)+)", workflow).group(1)
        self.assertNotIn("dist/", paths)
        self.assertNotIn("contents: write", workflow)


if __name__ == "__main__":
    unittest.main()
