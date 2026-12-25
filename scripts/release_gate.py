#!/usr/bin/env python3
"""Refuse to publish unless the release tag matches every package version and (with --tests) the tests pass.

The central publish runs check the repository out at the tag and run the repository's scripts, so the gate lives here:
scripts/publish-npm.sh calls it, and scripts/build_data_packages.py (the PyPI prepare step) calls it on a tag.
The tag is TARGET_REF_NAME in a central run, GITHUB_REF_NAME otherwise; outside a tag run there is nothing to match.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF_VARIABLES = ("TARGET_REF_TYPE", "TARGET_REF_NAME", "GITHUB_REF_TYPE", "GITHUB_REF_NAME")


def versions(root=ROOT):
    """Every place a package version is written, as {where: version}."""
    def text(path):
        return (root / path).read_text(encoding="utf-8")

    def find(path, pattern):
        match = re.search(pattern, text(path), re.M)
        if not match:
            raise SystemExit(f"release_gate: no version found in {path}")
        return match.group(1)

    js = json.loads(text("js/package.json"))
    number = r'"(\d+\.\d+\.\d+[^"]*)"'
    parts = dict(re.findall(r"^version(Major|Minor|Patch)=(\d+)", text("version.properties"), re.M))
    return {
        "version.properties": "{Major}.{Minor}.{Patch}".format(**parts),
        "js/package.json": js["version"],
        "js/package.json data dependency": js["dependencies"]["@hereliesaz/otherwise-data"],
        "python/pyproject.toml": find("python/pyproject.toml", "^version = " + number),
        "python/pyproject.toml data dependency": find("python/pyproject.toml", r"otherwise-engine-data==([\d.]+)"),
        "python/otherwise/__init__.py": find("python/otherwise/__init__.py", "^__version__ = " + number),
        "scripts/build_data_packages.py": find("scripts/build_data_packages.py", "^VERSION = " + number),
        "kotlin/build.gradle.kts": find("kotlin/build.gradle.kts", r"^version = .*\?: " + number),
        "kotlin/data/build.gradle.kts": find("kotlin/data/build.gradle.kts", r"^version = .*\?: " + number),
        "azp/package.json": json.loads(text("azp/package.json"))["version"],
        "azp/manifest.json": json.loads(text("azp/manifest.json"))["version"],
    }


def check_tag(env=None, found=None):
    env = os.environ if env is None else env
    prefix = "TARGET" if env.get("TARGET_REF_TYPE") else "GITHUB"
    found = versions() if found is None else found
    if env.get(f"{prefix}_REF_TYPE") == "tag":
        expected = env.get(f"{prefix}_REF_NAME", "").removeprefix("v")
    else:
        expected = found["version.properties"]
    wrong = {where: version for where, version in found.items() if version != expected}
    if wrong:
        raise SystemExit(f"release_gate: expected version {expected!r}, but " + ", ".join(f"{w} has {v}" for w, v in wrong.items()))


def run_tests(node=True):
    env = {k: v for k, v in os.environ.items() if k not in REF_VARIABLES}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    commands = [([sys.executable, "-m", "unittest", "discover", "-s", "python/tests"], ROOT, {"PYTHONPATH": str(ROOT / "python")}),
                ([sys.executable, "-m", "unittest", "discover", "-s", "ci", "-p", "test_*.py"], ROOT, {})]
    if node:
        commands.append((["npm", "test"], ROOT / "js", {}))
    for command, cwd, extra in commands:
        if subprocess.run(command, cwd=cwd, env={**env, **extra}).returncode:
            raise SystemExit("release_gate: tests failed: " + " ".join(command))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tests", action="store_true", help="also run the Python, CI and JS tests")
    args = parser.parse_args()
    check_tag()
    if args.tests:
        run_tests()


if __name__ == "__main__":
    main()
