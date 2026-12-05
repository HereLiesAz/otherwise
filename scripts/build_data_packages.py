#!/usr/bin/env python3
"""Assemble the four data packages into dist/ (npm and PyPI, core and SWOW) from data/, NOTICE.md and LICENSES/.

The SWOW package is separate because its terms (CC BY-NC-ND 3.0, non-commercial) differ from everything else.
Nothing is published here; `npm pack` / `python -m build` on each directory produce the artifacts.
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
VERSION = "0.2.0"
CORE_DIRS = ["core", "norms", "idioms", "vectors"]
SWOW_DIRS = ["swow"]
CORE_LICENSES = ["CC-BY-4.0.txt", "CC-BY-SA-4.0.txt"]
SWOW_LICENSES = ["CC-BY-NC-ND-3.0.txt"]

SWOW_NOTICE = """# Notice: SWOW association graph

`swow/edges.tsv` is a pruned adaptation of **Small World of Words, SWOW-EN18**: De Deyne, S., Navarro, D. J., Perfors, A., Brysbaert, M., & Storms, G. (2019). The "Small World of Words" English word association norms for over 12,000 cue words. Behavior Research Methods, 51, 987-1006. https://doi.org/10.3758/s13428-018-1115-7

License: CC BY-NC-ND 3.0 (LICENSE-CC-BY-NC-ND-3.0.txt). Non-commercial use only. The 20 strongest R123 responses per cue are kept (244,242 edges, 24,907 words) with R1 strengths. Cite the authors wherever you use it.

`swow/word-vectors.tsv` is computed from that graph (PPMI + truncated SVD, 128 dimensions, integers; see `word-vectors.json`). It is derived data under the same terms: non-commercial, attribution required.

It is shipped here as a graph derived from SWOW, on the package owner's position that this is not a redistribution of the source data and on their stated permission to reuse the data for research; separate permission from the authors for public redistribution has not been obtained. Anyone installing this package is bound by the license above. Do not use it commercially or pass it on in violation of its terms.
"""


def clean(path):
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True)


def copy(dirs, dest):
    for d in dirs:
        shutil.copytree(ROOT / "data" / d, dest / d)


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
        "files": [*dirs, "NOTICE.md", "LICENSE-*"],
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
        f'"""Data files for otherwise-engine. ROOT is the folder holding {", ".join(dirs)}."""\n'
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
    core_notice = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
    core_desc = "Data for the otherwise engine: concept library, definitions, WordNet/VerbNet lexicon, frequency norms, idioms, vectors."
    core_license = "SEE LICENSE IN NOTICE.md"
    swow_desc = "SWOW-EN18 word-association graph for the otherwise engine (CC BY-NC-ND 3.0, non-commercial)."
    npm("@hereliesaz/otherwise-data", core_desc, core_license, CORE_DIRS, CORE_LICENSES, core_notice)
    npm("@hereliesaz/otherwise-data-swow", swow_desc, "CC-BY-NC-ND-3.0", SWOW_DIRS, SWOW_LICENSES, SWOW_NOTICE)
    py("otherwise-engine-data", "otherwise_data", core_desc, core_license, CORE_DIRS, CORE_LICENSES, core_notice)
    py("otherwise-engine-data-swow", "otherwise_data_swow", swow_desc, "CC-BY-NC-ND-3.0", SWOW_DIRS, SWOW_LICENSES, SWOW_NOTICE)
    print("data packages written under", DIST)


if __name__ == "__main__":
    sys.exit(main())
