#!/usr/bin/env python3
"""Assemble the otherwise skill (build/otherwise/ and otherwise.skill) from this repository.

Usage: python3 scripts/build_skill.py [--skip-engine]
The compiled engine comes from js/engine (run scripts/build-engine.mjs after Gradle, or leave --skip-engine off and
this script runs both). The skill is a generated artifact: edit skill/SKILL.md, js/, data/ and kotlin/, not the output.
"""
import argparse
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "otherwise"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-engine", action="store_true", help="use the existing js/engine instead of rebuilding it")
    args = parser.parse_args()
    if not args.skip_engine:
        subprocess.run([str(ROOT / "scripts" / "kotlin-check.sh")], check=True)
        subprocess.run(["node", str(ROOT / "scripts" / "build-engine.mjs")], check=True)
    if not (ROOT / "js" / "engine" / "index.mjs").exists():
        sys.exit("js/engine is missing; build the engine first")
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    shutil.copy2(ROOT / "skill" / "SKILL.md", OUT / "SKILL.md")
    shutil.copy2(ROOT / "NOTICE.md", OUT / "NOTICE.md")
    shutil.copytree(ROOT / "LICENSES", OUT / "LICENSES")
    for d in ("bin", "src", "engine"):
        shutil.copytree(ROOT / "js" / d, OUT / d)
    (OUT / "bin" / "otherwise.mjs").unlink()  # the skill calls the scripts directly
    shutil.copytree(ROOT / "data", OUT / "data")
    (OUT / "package.json").write_text('{"type":"module"}\n')  # makes the .mjs/.js layout resolve as ES modules
    archive = ROOT / "otherwise.skill"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(OUT.rglob("*")):
            if path.is_file():
                z.write(path, Path("otherwise") / path.relative_to(OUT))
    print(f"wrote {archive} ({archive.stat().st_size // 1024} KiB)")


if __name__ == "__main__":
    main()
