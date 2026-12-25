#!/usr/bin/env python3
"""Assemble the two data packages into dist/ (npm and PyPI) from data/, NOTICE.md and LICENSES/.

Each package carries every data directory, SWOW included, so its license is a mixed expression: the SWOW files are
CC BY-NC-ND 3.0 (non-commercial) and the rest keep their own terms (see NOTICE.md). One package, one place to attribute.
Nothing is published here; `npm pack` / `python -m build` on each directory produce the artifacts.
"""
import io
import json
import os
import shutil
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
VERSION = "0.7.4"
DATA_DIRS = ["core", "norms", "idioms", "vectors", "swow"]
LICENSE_FILES = ["CC-BY-4.0.txt", "CC-BY-SA-4.0.txt", "CC-BY-NC-ND-3.0.txt"]

SIZE_LIMIT = 100_000_000  # PyPI's default per-file limit, on the compressed archive


class _Counter(io.RawIOBase):
    size = 0

    def write(self, data):
        self.size += len(data)
        return len(data)

    def writable(self):
        return True


def check_size(directory, limit=SIZE_LIMIT):
    """Compressed size of a package directory; exits above `limit` so an oversized package fails before upload."""
    counter = _Counter()
    with tarfile.open(fileobj=counter, mode="w|gz") as archive:
        archive.add(directory, arcname=directory.name)
    if counter.size > limit:
        sys.exit(f"{directory.name} compresses to {counter.size} bytes, over the {limit} byte limit")
    return counter.size


def clean(path):
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True)


def copy(dirs, dest):
    for d in dirs:
        shutil.copytree(ROOT / "data" / d, dest / d)
    # Observed term graphs and sparse vectors (no text) that every rank run reads for research evidence.
    # Runs a newer run replaced (derived-superseded.txt) stay out: shipping both would count the same sources twice.
    derived = ROOT / "research" / "corpora" / "derived"
    lines = (ROOT / "research" / "corpora" / "derived-superseded.txt").read_text(encoding="utf-8").splitlines()
    retired = {l.strip() for l in lines if l.strip() and not l.lstrip().startswith("#")}
    shutil.copytree(derived, dest / "evidence",
                    ignore=lambda d, names: [n for n in names if Path(d) == derived and n in retired])


def licenses(names, dest):
    for n in names:
        shutil.copy2(ROOT / "LICENSES" / n, dest / f"LICENSE-{n}")


def npm(name, desc, license_field, dirs, lic, notice_text):
    d = DIST / "npm" / name.split("/")[1]
    clean(d)
    copy(dirs, d)
    licenses(lic, d)
    (d / "NOTICE.md").write_text(notice_text, encoding="utf-8")
    (d / "package.json").write_text(json.dumps({
        "name": name, "version": VERSION, "description": desc, "license": license_field,
        "repository": {"type": "git", "url": "git+https://github.com/HereLiesAz/otherwise.git"},
        "files": [*dirs, "evidence", "NOTICE.md", "LICENSE-*"],
        "exports": {"./package.json": "./package.json"},
    }, indent=2) + "\n", encoding="utf-8")


def py(dist_name, module, desc, license_field, dirs, lic, notice_text):
    d = DIST / "python" / dist_name
    clean(d)
    pkg = d / module
    pkg.mkdir()
    copy(dirs, pkg)
    licenses(lic, pkg)
    (pkg / "NOTICE.md").write_text(notice_text, encoding="utf-8")
    (pkg / "__init__.py").write_text(
        f'"""Data files for otherwise-engine. ROOT is the folder holding {", ".join(dirs)} and evidence."""\n'
        "from pathlib import Path\n\nROOT = Path(__file__).resolve().parent\n", encoding="utf-8")
    (d / "pyproject.toml").write_text(f'''[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "{dist_name}"
version = "{VERSION}"
description = "{desc}"
requires-python = ">=3.9"
license = {{ text = "{license_field}" }}
readme = "{module}/NOTICE.md"

[tool.setuptools]
packages = ["{module}"]
include-package-data = true

[tool.setuptools.package-data]
{module} = ["**/*"]
''', encoding="utf-8")


def main():
    if (os.environ.get("TARGET_REF_TYPE") or os.environ.get("GITHUB_REF_TYPE")) == "tag":
        # The central PyPI publish runs only this script before uploading, so the release checks live here.
        import release_gate
        release_gate.check_tag()
        release_gate.run_tests(node=False)
    notice = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
    desc = ("Data for the otherwise engine: concept library, lexicon, norms, idioms, vectors, the SWOW word-association graph and research evidence graphs. "
            "Mixed licenses; the SWOW files are CC BY-NC-ND 3.0 (non-commercial). See NOTICE.md.")
    license_field = "SEE LICENSE IN NOTICE.md"
    npm("@hereliesaz/otherwise-data", desc, license_field, DATA_DIRS, LICENSE_FILES, notice)
    py("otherwise-engine-data", "otherwise_data", desc, license_field, DATA_DIRS, LICENSE_FILES, notice)
    for package in (DIST / "npm" / "otherwise-data", DIST / "python" / "otherwise-engine-data"):
        print(f"{package.name}: {check_size(package)} bytes compressed")
    print("data packages written under", DIST)


if __name__ == "__main__":
    sys.exit(main())
