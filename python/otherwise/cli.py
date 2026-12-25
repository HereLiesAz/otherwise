"""Command line: ``python -m otherwise rank|prompt|intent`` (essentials of the JS rank.mjs)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import List, Optional

from .browser_api import AssociationIndex, rank_associations, synthesis_prompt_with_context
from .concept_rows import parse_concept_rows
from .data import DataDir, DataFileNotFoundError
from .intent import plan_intent
from .secondary import SecondaryGraph, terms_for

#: Line that starts the evidence section of ``rank`` output; one JSON object per ranked pair follows.
EVIDENCE_MARK = "#evidence"
MODES = ["PROBLEM_SOLVING", "RHETORICAL_REFRAME", "CREATIVE_WRITING", "IMAGE_PREMISE"]


class _Fail(Exception):
    pass


def _lines(body: str) -> List[str]:
    return [l for l in body.split("\n") if l and not l.startswith("#")]


def _prompt(args, data: DataDir) -> str:
    if args.mode not in MODES:
        raise _Fail(f'MODE must be one of {", ".join(MODES)}; got "{args.mode}"')
    if not args.anchor or not args.remote:
        raise _Fail("prompt needs a non-empty ANCHOR and REMOTE")
    if not math.isfinite(args.idiom_min):
        raise _Fail("--idiom-min needs a number between 0 and 1")
    norms = Path(args.norms).read_text(encoding="utf-8") if args.norms else (data.read("norms") if args.bundled_norms else "")
    return synthesis_prompt_with_context(args.anchor, args.remote, args.bridges, args.mode, args.device,
                                         data.read("definitions"), data.read("lexicon"), norms, data.read("idioms"),
                                         args.idiom_min)


def _rank(args, data: DataDir) -> str:
    text = sys.stdin.read()
    try:
        parsed = json.loads(text.strip() or "{}")
    except ValueError as e:
        raise _Fail(f"stdin is not valid JSON ({e})")
    if not isinstance(parsed, dict):
        raise _Fail("stdin must be a JSON object")
    for key in ("rows", "observations", "embeddings"):
        value = parsed.get(key, [])
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            raise _Fail(f'"{key}" must be an array of strings')
    words = parsed.get("words", {})
    if not isinstance(words, dict) or not all(isinstance(x, str) for x in words.values()):
        raise _Fail('"words" must be an object of id to word')
    rows = list(parsed.get("rows", []))
    observations = list(parsed.get("observations", []))
    if args.library:
        have = {r.split("\t")[0] for r in rows}
        rows += [l for l in _lines(data.read("library")) if l.split("\t")[0] not in have]
    dropped = set()
    if args.anchors is not None:
        keep = {a for a in args.anchors.split(",") if a}
        if not keep:
            raise _Fail("--anchors needs a comma-separated list of PROBLEM_TENSION ids")
        tensions = {r.split("\t")[0] for r in rows if r.split("\t")[1:2] == ["PROBLEM_TENSION"]}
        for a in sorted(keep - tensions):
            raise _Fail(f'--anchors: "{a}" is not a PROBLEM_TENSION row')
        dropped = tensions - keep
        rows = [r for r in rows if r.split("\t")[1:2] != ["PROBLEM_TENSION"] or r.split("\t")[0] in keep]
    # A bridge named in a row but never declared gets an empty MECHANISM_BRIDGE row, reported on stderr.
    declared = {f[0] for f in (r.split("\t") for r in rows) if f[1:2] == ["MECHANISM_BRIDGE"]}
    added = []
    for row in rows:
        f = row.split("\t")
        if len(f) == 4:
            for b in (x for x in f[3].split("|") if x):
                if b not in declared:
                    declared.add(b)
                    added.append(b)
    if added:
        print(f"otherwise: added {len(added)} missing MECHANISM_BRIDGE row(s): {', '.join(added)}", file=sys.stderr)
    rows += [f"{b}\tMECHANISM_BRIDGE\t\t" for b in added]
    try:
        rows = parse_concept_rows("\n".join(rows))  # also drops blank and "#" rows
    except ValueError as e:
        raise _Fail(str(e))
    embeddings = [e for e in parsed.get("embeddings", []) if e.split("\t")[0] not in dropped]
    # Cosine is only meaningful inside one encoder, so supplied vectors are used alone unless the caller says they
    # come from the bundled encoder.
    if embeddings and not args.no_vectors and not args.keep_bundled_vectors:
        print("otherwise: using the supplied embeddings only; --keep-bundled-vectors adds the bundled ones if both come from the same encoder", file=sys.stderr)
    elif not args.no_vectors:
        known = {r.split("\t")[0] for r in rows}
        supplied_ids = {e.split("\t")[0] for e in embeddings}
        try:
            vector_lines = [l for l in data.read("vectors").splitlines() if l and not l.startswith("#")]
        except DataFileNotFoundError:
            vector_lines = []
            print("otherwise: no vectors/vectors.tsv in this data directory; no cosine", file=sys.stderr)
        bundled = [l for l in vector_lines if l.split("\t")[0] in known and l.split("\t")[0] not in supplied_ids]
        # Supplied vectors of another dimension cannot be compared with the bundled ones; use the supplied set alone.
        dims = {len(e.split("\t")[1].split(",")) for e in embeddings if "\t" in e}
        if bundled and dims - {len(bundled[0].split("\t")[1].split(","))}:
            print("otherwise: supplied embeddings differ in dimension from the bundled vectors; not appending bundled vectors", file=sys.stderr)
            bundled = []
        embeddings += bundled
        concept_ids = {r.split("\t")[0] for r in rows if r.split("\t")[1] != "MECHANISM_BRIDGE"}
        concepts = len(concept_ids)
        if bundled:
            print(f"otherwise: bundled vectors cover {sum(1 for e in embeddings if e.split(chr(9))[0] in concept_ids)} of {concepts} concepts; pairs without both vectors have no cosine", file=sys.stderr)
    if args.history:
        p = Path(args.history)
        history = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
        if not isinstance(history, list):
            raise _Fail(f"{p}: expected a JSON array")
        history = [h for h in history if isinstance(h, dict)]
        observations += [f"{h['anchor']}\t{h['remote']}" for h in history if h.get("anchor") and h.get("remote")]
    weight = args.remote_weight
    if not math.isfinite(weight) or weight < 0:
        raise _Fail("--remote-weight needs a number of at least 0")
    swow = args.swow is not None
    costs: List[str] = []
    index = None
    word_of = data.swow_words()
    if swow or weight > 0:
        word_of.update(words)
        edges = Path(args.swow) / "edges.tsv" if args.swow else data.path("edges")
        if args.swow or edges.is_file():
            index = AssociationIndex(edges.read_text(encoding="utf-8"))
            costs = index.costs("\n".join(f"{i}\t{w}" for i, w in word_of.items()), rows)
        else:  # data/swow/ deleted: the engine works, remoteness is unknown
            print("otherwise: no swow/edges.tsv in this data directory; remoteness is unknown", file=sys.stderr)
    out = []
    word_vecs: List[str] = []
    if not args.no_word_vectors:
        try:
            index_wv = data.word_vector_index()
        except FileNotFoundError:
            if args.word_vectors:
                raise
            index_wv = None
            print("otherwise: no swow/word-vectors.tsv in this data directory; using MiniLM distances only", file=sys.stderr)
    if not args.no_word_vectors and index_wv is not None:
        word_vecs = index_wv.rows("\n".join(f"{i}\t{w}" for i, w in {**data.swow_words(), **parsed.get("words", {})}.items()), rows)
    for line in rank_associations(rows, observations, embeddings, costs, weight, word_vecs):
        f = line.split("\t")
        base = f[:6]
        if not swow:
            out.append("\t".join(base))
            continue
        found = index.path(word_of.get(f[0], f[0]).lower(), word_of.get(f[1], f[1]).lower()) if index else ""
        hops, cost = found.split("\t")[:2] if found else ("", "")
        out.append("\t".join(base + [hops, f"{float(cost):.3f}" if cost else ""]))
    evidence = None if args.no_secondary else _evidence(args, data, out, {**word_of, **parsed.get("words", {})})
    if args.secondary_json:
        if evidence is None:
            raise _Fail("--secondary-json needs research evidence, which --no-secondary or a missing evidence directory leaves out")
        Path(args.secondary_json).write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    ranked = "\n".join(out)
    if evidence:  # a second section: the ranked rows above it are exactly what they were without evidence
        ranked += "\n" + EVIDENCE_MARK + "\n" + "\n".join(json.dumps(p, ensure_ascii=False) for p in evidence)
    return ranked


def _evidence(args, data: DataDir, ranked: List[str], words) -> Optional[list]:
    """Per-pair research evidence for the ranked pairs; None when there is no evidence directory (said once on stderr)."""
    directory = Path(args.secondary) if args.secondary else data.evidence_dir()
    if directory is None:
        print("otherwise: no research evidence found (install otherwise-engine-data or pass --secondary DIR); ranking without it", file=sys.stderr)
        return None
    if args.secondary_limit < 0 or args.secondary_pairs < 0:
        raise _Fail("--secondary-limit and --secondary-pairs need a nonnegative integer")
    graph = SecondaryGraph(directory)
    report = []
    if args.secondary_pairs and len(ranked) > args.secondary_pairs:
        print(f"otherwise: research evidence for the top {args.secondary_pairs} of {len(ranked)} pairs; --secondary-pairs 0 for all", file=sys.stderr)
        ranked = ranked[:args.secondary_pairs]
    for line in ranked:
        anchor, remote = line.split("\t")[:2]
        pair = {"anchor": anchor, "remote": remote, "bridge": {}}
        for a in terms_for(anchor, words):
            for b in terms_for(remote, words):
                for field, hits in graph.bridge(a, b, args.secondary_limit).items():
                    pair["bridge"].setdefault(field, []).extend(hits)
        pair["anchor_evidence"] = {t: graph.evidence(t, args.secondary_limit) for t in terms_for(anchor, words)}
        pair["remote_evidence"] = {t: graph.evidence(t, args.secondary_limit) for t in terms_for(remote, words)}
        report.append(pair)
    return report


def _secondary(args) -> str:
    graph = SecondaryGraph(args.directory)
    if args.bridge:
        if len(args.terms) != 2:
            raise _Fail("--bridge needs exactly two terms")
        found = graph.bridge(args.terms[0], args.terms[1], args.limit)
    else:
        found = {t: graph.evidence(t, args.limit) for t in args.terms}
    return json.dumps(found, indent=2, ensure_ascii=False)


def main(argv: Optional[List[str]] = None) -> int:
    """Entry point; returns the process exit code."""
    parser = argparse.ArgumentParser(prog="python -m otherwise", description=__doc__)
    parser.add_argument("--data", help="data directory (default: $OTHERWISE_DATA, then the repository's data/)")
    sub = parser.add_subparsers(dest="command", required=True)
    r = sub.add_parser("rank", help='rank pairs from stdin JSON {"rows","observations","embeddings","words"}')
    r.add_argument("--library", action="store_true", help="merge the bundled library under the supplied rows")
    r.add_argument("--vectors", action="store_true", help="accepted and ignored: the bundled MiniLM vectors are on by default")
    r.add_argument("--no-vectors", action="store_true", help="turn off the bundled MiniLM vectors (no cosine distance)")
    r.add_argument("--anchors", help="comma-separated PROBLEM_TENSION ids to rank")
    r.add_argument("--swow", nargs="?", const="", default=None, metavar="DIR",
                   help="append swow_hops and swow_cost columns (DIR holds edges.tsv)")
    r.add_argument("--word-vectors", action="store_true", help="accepted and ignored: SWOW-derived word vectors are on by default")
    r.add_argument("--no-word-vectors", action="store_true",
                   help="turn off the SWOW-derived word vectors (pairs then use the MiniLM distance only, as before they existed)")
    r.add_argument("--remote-weight", type=float, default=0.0, help="weight of scaled remoteness added to novelty")
    r.add_argument("--secondary", metavar="DIR", help="use this directory of materialized research graphs instead of the bundled evidence")
    r.add_argument("--no-secondary", action="store_true", help="leave the research evidence section out of the output")
    r.add_argument("--secondary-json", metavar="FILE", help="also write the per-pair research evidence to this file")
    r.add_argument("--secondary-limit", type=int, default=5, help="evidence items per field (default 5)")
    r.add_argument("--secondary-pairs", type=int, default=20, help="pairs, best first, that get research evidence (default 20; 0 = all)")
    r.add_argument("--keep-bundled-vectors", action="store_true",
                   help="also use the bundled MiniLM vectors beside supplied embeddings (only if yours are from the same encoder)")
    r.add_argument("--history", help="JSON array of earlier choices ({anchor, remote}); counted as observed")
    p = sub.add_parser("prompt", help="print a synthesis prompt with reference blocks")
    p.add_argument("mode", help="one of " + ", ".join(MODES))
    p.add_argument("anchor")
    p.add_argument("remote")
    p.add_argument("bridges", nargs="?", default="", help='pipe-separated mechanism ids, e.g. "buffering|threshold"')
    p.add_argument("device", nargs="?", default="chiasmus", help="rhetorical device (RHETORICAL_REFRAME)")
    p.add_argument("--norms", help="norms TSV file ranking lexical words by familiarity")
    p.add_argument("--bundled-norms", action="store_true", help="use the data directory's norms/norms.tsv")
    p.add_argument("--idiom-min", type=float, default=0.4, help="minimum idiom/mechanism cosine (default 0.4)")
    q = sub.add_parser("secondary", help="look up observed research evidence for terms (independent of ranking)")
    q.add_argument("directory", help="directory of materialized research graphs")
    q.add_argument("terms", nargs="+")
    q.add_argument("--bridge", action="store_true", help="show shared context for exactly two terms")
    q.add_argument("--limit", type=int, default=5)
    sub.add_parser("intent", help="replay intent session JSON from stdin; requires no bundled data")
    args = parser.parse_args(argv)
    try:
        if args.command == "intent":
            session = json.loads(sys.stdin.read())
            keys = ("axes", "options", "comparisons", "events")
            if not isinstance(session, dict) or any(not isinstance(session.get(k), list) or
                    any(not isinstance(row, str) for row in session[k]) for k in keys):
                raise _Fail("Expected axes, options, comparisons and events arrays of strings")
            print("\n".join(plan_intent(*(session[k] for k in keys))))
        elif args.command == "secondary":
            print(_secondary(args))
        else:
            data = DataDir(args.data)
            print(_rank(args, data) if args.command == "rank" else _prompt(args, data))
    except (_Fail, OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as e:
        print(f"otherwise: {e}", file=sys.stderr)
        return 1
    return 0
