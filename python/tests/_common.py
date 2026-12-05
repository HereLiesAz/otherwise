"""Shared paths: repo root, fixtures and the data directory."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
FIXTURES = ROOT / "tests" / "fixtures"

from otherwise import DataDir  # noqa: E402

DATA = DataDir(os.environ.get("OTHERWISE_DATA") or ROOT / "data")


def fixture_lines(name, comments=False):
    """Non-blank lines of a fixture (comments dropped unless ``comments``)."""
    return [l for l in (FIXTURES / name).read_text(encoding="utf-8").split("\n")
            if l.strip() and (comments or not l.startswith("#"))]
