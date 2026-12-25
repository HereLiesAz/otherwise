#!/usr/bin/env python3
"""Copy a merged crawler graph (the GitLab `merge` job's artifact) into research/corpora/derived/NAME.

Only the files a merge produces are accepted (per-field nodes.tsv, edges.tsv, vectors.jsonl, plus graph-manifest.json and
provenance.jsonl), so no stray or text-bearing file can be committed. A destination that already exists is refused unless
--replace is given, and no file may exceed GitHub's 100 MB limit (checked at 50 MiB, with margin).

An unsharded crawler run (`acquisition-output`) also carries the collector's own run `manifest.json` (status, parameters, counts,
failures). It is not part of a merged graph, so it is skipped and never copied; every other unexpected file is still refused.
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

LIMIT = 50 * 1024 * 1024
TOP = {"graph-manifest.json", "provenance.jsonl"}
SKIPPED = {"manifest.json"}
PER_FIELD = {"nodes.tsv", "edges.tsv", "vectors.jsonl"}
NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,62}")
FIELD_DIR = re.compile(r"[a-z0-9_]+--[a-z0-9_]+")


# What a merged graph may say. Anything else (a page body, a new field) is refused until it is added here on purpose.
PROVENANCE_KEYS = {
    "id", "sector", "field", "subfield", "source", "content_sha256", "nodes", "edges", "record_kind", "domain", "url",
    "rights", "acquisition", "title", "license", "doi", "year", "category", "warc_id", "date", "pageid", "revid",
    "journal", "fulltext_url", "used_fulltext", "task", "downloads", "likes", "pmcid", "duplicate_of_shard",
}
TITLE_LIMIT, VALUE_LIMIT, TERM_LIMIT, TERM_WORDS = 1000, 4000, 512, 3
HEADERS = {"nodes.tsv": ["term", "document_frequency", "balanced_rate"],
           "edges.tsv": ["left", "right", "document_frequency", "balanced_rate", "context_ppmi"]}


def _term(value):
    return isinstance(value, str) and len(value) <= TERM_LIMIT and len(value.split()) <= TERM_WORDS


def check_contents(path):
    """Raise ValueError if a graph file holds anything that could be source text."""
    with path.open(encoding="utf-8") as lines:
        for number, line in enumerate(lines, 1):
            line = line.rstrip("\r\n")
            if not line:
                continue
            try:
                if path.name in HEADERS:
                    cells, header = line.split("\t"), HEADERS[path.name]
                    cells = [c[1:-1].replace('""', '"') if len(c) > 1 and c[0] == c[-1] == '"' else c for c in cells]
                    terms = 1 if path.name == "nodes.tsv" else 2
                    if number == 1:
                        ok = cells == header
                    else:
                        ok = len(cells) == len(header) and all(map(_term, cells[:terms]))
                        [float(c) for c in cells[terms:]]
                else:
                    row = json.loads(line)
                    if path.name == "vectors.jsonl":
                        ok = (set(row) == {"term", "context"} and _term(row["term"])
                              and all(_term(k) and isinstance(v, (int, float)) for k, v in row["context"].items()))
                    else:
                        ok = set(row) <= PROVENANCE_KEYS and all(
                            not isinstance(v, (dict, list)) and len(str(v)) <= (TITLE_LIMIT if k == "title" else VALUE_LIMIT)
                            for k, v in row.items())
            except (ValueError, TypeError, AttributeError):
                ok = False
            if not ok:
                raise ValueError(f"{path.parent.name}/{path.name} line {number}: not graph data")


def check(source):
    """Return the files to copy, relative to `source`, or raise ValueError naming what is wrong."""
    source = Path(source)
    if not (source / "graph-manifest.json").is_file():
        raise ValueError("graph-manifest.json is missing: this is not a merged graph")
    files = []
    for path in sorted(source.rglob("*")):
        if path.is_dir():
            continue
        rel = path.relative_to(source)
        parts = rel.parts
        if len(parts) == 1 and parts[0] in SKIPPED and not path.is_symlink():
            continue
        ok = (len(parts) == 1 and parts[0] in TOP) or (len(parts) == 2 and FIELD_DIR.fullmatch(parts[0]) and parts[1] in PER_FIELD)
        if not ok or path.is_symlink():
            raise ValueError(f"Unexpected file in merged graph: {rel}")
        if path.stat().st_size > LIMIT:
            raise ValueError(f"{rel} is larger than {LIMIT} bytes")
        if path.name != "graph-manifest.json":
            check_contents(path)
        files.append(rel)
    if not any(f.name == "nodes.tsv" for f in files):
        raise ValueError("The merged graph has no field graphs")
    return files


def save(source, name, derived, replace=False):
    if not NAME.fullmatch(name):
        raise ValueError("name must be lowercase letters, digits, dot, dash or underscore")
    files = check(source)
    destination = Path(derived) / name
    if destination.exists():
        if not replace:
            raise ValueError(f"{destination} already exists; pass --replace to overwrite it")
        shutil.rmtree(destination)
    for rel in files:
        (destination / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(source) / rel, destination / rel)
    return destination, len(files)


def main(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", required=True, help="extracted merged-output directory")
    p.add_argument("--name", required=True, help="destination directory name under --derived")
    p.add_argument("--derived", default="research/corpora/derived")
    p.add_argument("--replace", action="store_true")
    args = p.parse_args(argv)
    try:
        destination, count = save(args.source, args.name, args.derived, args.replace)
    except ValueError as exc:
        raise SystemExit(f"save_graphs: {exc}")
    print(f"saved {count} files to {destination}")


if __name__ == "__main__":
    main(sys.argv[1:])
