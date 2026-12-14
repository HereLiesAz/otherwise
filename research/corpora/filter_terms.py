#!/usr/bin/env python3
"""Filter noise terms out of finished graphs and vectors; write a NEW filtered copy and an audit report.

Collectors keep everything. This step runs afterwards, reads graph or vector directories, and never modifies them.
Every removal is recorded in `filtered-terms.tsv` (term, run, field, reason, evidence) and `filter-report.json`, so a
different threshold can be tried by re-running; nothing is removed silently.

Input is either `--derived DIR` (source runs selected with --include / --superseded exactly as merge_derived.py does;
each run's fields are rewritten under OUT/<run>/<field>/ with filtered nodes.tsv, edges.tsv and vectors.jsonl, and an
updated graph-manifest.json; provenance.jsonl is not copied) or `--merged DIR` (a merge_derived.py output with
vector-sources.jsonl; each field's vectors.jsonl and audit file are rewritten).

Reasons, in priority order:
- stoplist: the term is in a --stoplist file. boilerplate-seed.txt is a SEED and test aid for that option, not the mechanism.
- boilerplate: data-driven, across the selected runs. A term is flagged when ALL hold:
    runs >= B            appears in at least B distinct source runs;
    sectors >= S         in at least S distinct sectors;
    web_runs >= W        in at least W web-crawled runs (names starting wayback- or commoncrawl-) its balanced_rate is
                         in the top decile of some field (fraction of that field's terms with a strictly lower rate
                         >= --web-decile);
    web_sectors >= WS    those top-decile web fields span at least WS distinct sectors (site furniture is high
                         across nearly all sectors; topical words concentrate in their own);
    reference_max < P    in the reference runs it is absent or its best rate fraction is below P. Reference runs
                         default to every selected run that is NOT web-crawled (scholarly and title corpora), so words
                         that are genuinely topical in a title or scholarly corpus ('business', 'story', 'love')
                         are kept; --scholarly-run NAME (repeatable) restricts the reference set.
  By default (--scope web) a flagged term is removed only from web runs; every other run is left untouched and is not
  copied to the output. --scope all removes it from every selected run. In --merged mode no rates exist, so the rate
  conditions are replaced by: contributed by at least W web runs and by no non-web run.
- empty_vector: with --drop-empty-vectors, or small_context with --min-context-size N: the term's vector has fewer than N
  non-zero context entries after boilerplate terms are removed from contexts. Evaluated once; no cascade.
Edges touching a removed term are dropped (their balanced_rate and context_ppmi are NOT recomputed). Vectors drop removed
terms and removed context entries, then are re-L2-normalized. Fields with fewer than --degenerate-below terms are listed
in the report and, if fewer than --min-field-terms, omitted (recorded).
"""
import argparse
import bisect
import csv
import json
import math
import shutil
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import merge_derived as md

DEFAULTS = {"min_runs": 3, "min_sectors": 3, "min_web_runs": 2, "min_web_sectors": 3, "web_decile": 0.9, "scholarly_max": 0.8}
SCHOLARLY = None  # default: every selected run that is not web-crawled
WEB_PREFIXES = ("wayback-", "commoncrawl-")
REASON_ORDER = ("stoplist", "boilerplate", "empty_vector", "small_context")


def read_stoplist(path):
    terms = set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip().lower()
        if line:
            terms.add(line)
    return terms


def popcount(x):
    return bin(x).count("1")


def is_web(name, prefixes):
    return name.startswith(tuple(prefixes))


def reference_runs(names, web_prefixes, scholarly):
    """Reference (non-web) run names: the explicit --scholarly-run list, else every selected non-web run."""
    return set(scholarly) if scholarly else {n for n in names if not is_web(n, web_prefixes)}


def collect_features(derived, names, params, web_prefixes, scholarly):
    """Pass 1: per term [runs_mask, sectors_mask, web_top_runs_mask, reference_max_fraction (-1 absent), web_top_sectors_mask]."""
    feats = {}
    sectors = {}
    for i, name in enumerate(names):
        src = md.load_source(derived, name, ("nodes.tsv",))
        web, sch = is_web(name, web_prefixes), name in reference_runs(names, web_prefixes, scholarly)
        for key, directory in src["fields"].items():
            sector = sectors.setdefault(key.partition("--")[0], len(sectors))
            rows = [(t, float(r)) for t, _df, r in md.read_tsv(directory / "nodes.tsv", md.NODE_HEADER)]
            ordered = sorted(r for _, r in rows)
            n = len(ordered)
            for term, rate in rows:
                frac = bisect.bisect_left(ordered, rate) / n
                f = feats.get(term)
                if f is None:
                    f = feats[term] = [0, 0, 0, -1.0, 0]
                f[0] |= 1 << i
                f[1] |= 1 << sector
                if web and frac >= params["web_decile"]:
                    f[2] |= 1 << i
                    f[4] |= 1 << sector
                if sch and frac > f[3]:
                    f[3] = frac
    return feats


def criteria(f, params):
    return {"runs": popcount(f[0]) >= params["min_runs"], "sectors": popcount(f[1]) >= params["min_sectors"],
            "web_runs": popcount(f[2]) >= params["min_web_runs"],
            "web_sectors": popcount(f[4]) >= params["min_web_sectors"], "scholarly": f[3] < params["scholarly_max"]}


def evidence(f):
    return f"runs={popcount(f[0])};sectors={popcount(f[1])};web_top_runs={popcount(f[2])};web_top_sectors={popcount(f[4])};reference_max={f[3]:.3f}"


def flag_boilerplate(feats, params):
    return {t: evidence(f) for t, f in sorted(feats.items()) if all(criteria(f, params).values())}


def distribution_report(feats, params):
    runs, sectors, web = Counter(), Counter(), Counter()
    for f in feats.values():
        runs[popcount(f[0])] += 1
        sectors[popcount(f[1])] += 1
        web[popcount(f[2])] += 1
    grid = {}
    for ws in (2, 3, 4, 5, 6):
        for w in (1, 2, 3):
            for ref in (0.5, 0.8, 1.01):
                p = dict(params, min_web_sectors=ws, min_web_runs=w, scholarly_max=ref)
                grid[f"WS{ws}_W{w}_P{ref}"] = sum(all(criteria(f, p).values()) for f in feats.values())
    return {"terms": len(feats), "terms_by_run_count": dict(sorted(runs.items())),
            "terms_by_sector_count": dict(sorted(sectors.items())),
            "terms_by_web_top_decile_runs": dict(sorted(web.items())),
            "flagged_by_threshold_grid_other_params_at_defaults": grid}


def borderline(feats, params, limit=20):
    """Kept terms failing exactly one criterion: half one short on a count, half just above the reference cap."""
    sch, cnt = [], []
    for t, f in feats.items():
        c = criteria(f, params)
        if sum(not v for v in c.values()) != 1 or popcount(f[2]) < 1:
            continue
        failed = next(k for k, v in c.items() if not v)
        row = {"term": t, "failed": failed, "evidence": evidence(f)}
        if failed == "scholarly":  # i.e. the reference-run cap
            sch.append((f[3], t, row))
        else:
            cnt.append((-popcount(f[2]), -popcount(f[0]), t, row))
    sch.sort(key=lambda x: x[:2])
    cnt.sort(key=lambda x: x[:3])
    half = limit // 2
    return [r for *_, r in cnt[:half]] + [r for *_, r in sch[:limit - min(half, len(cnt))]]


def write_vector_file(path_in, path_out, removed):
    count_in = count_out = empty = 0
    with Path(path_out).open("w", encoding="utf-8") as f:
        for term, ctx in md.read_vectors(path_in):
            count_in += 1
            if term in removed:
                continue
            kept = {k: v for k, v in ctx.items() if k not in removed}
            norm = math.sqrt(sum(v * v for v in kept.values()))
            out = {k: round(v / norm, 8) for k, v in sorted(kept.items())} if norm else {}
            empty += not out
            count_out += 1
            f.write(json.dumps({"term": term, "context": out}) + "\n")
    return count_in, count_out, empty


def filter_field(src_dir, out_dir, boiler, stop, drop_empty, min_context, max_bytes, run, field, terms_writer):
    """Rewrite one field; returns its report row."""
    nodes = list(md.read_tsv(src_dir / "nodes.tsv", md.NODE_HEADER))
    reasons = {}
    for term, _df, _r in nodes:
        if term in stop:
            reasons[term] = ("stoplist", "stoplist")
        elif term in boiler:
            reasons[term] = ("boilerplate", boiler[term])
    removed = set(reasons)
    threshold = max(min_context or 0, 1 if drop_empty else 0)
    if threshold:
        sizes = {}
        for term, ctx in md.read_vectors(src_dir / "vectors.jsonl"):
            if term not in removed:
                sizes[term] = sum(k not in removed for k in ctx)
        for term, size in sorted(sizes.items()):
            if size < threshold:
                kind = "empty_vector" if size == 0 else "small_context"
                reasons[term] = (kind, f"context_size={size};threshold={threshold}")
        removed = set(reasons)
    out_dir.mkdir(parents=True)
    with (out_dir / "nodes.tsv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(md.NODE_HEADER)
        w.writerows(r for r in nodes if r[0] not in removed)
    edges_in = edges_out = 0
    with (out_dir / "edges.tsv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(md.EDGE_HEADER)
        for row in md.read_tsv(src_dir / "edges.tsv", md.EDGE_HEADER):
            edges_in += 1
            if row[0] not in removed and row[1] not in removed:
                edges_out += 1
                w.writerow(row)
    _vin, vout, empty = write_vector_file(src_dir / "vectors.jsonl", out_dir / "vectors.jsonl", removed)
    for name in ("nodes.tsv", "edges.tsv", "vectors.jsonl"):
        md.check_size(out_dir / name, max_bytes)
    for term in sorted(reasons):
        kind, ev = reasons[term]
        terms_writer.writerow([term, run, field, kind, ev])
    by_reason = Counter(k for k, _ in reasons.values())
    return {"run": run, "field": field, "nodes_in": len(nodes), "nodes_out": len(nodes) - len(removed),
            "edges_in": edges_in, "edges_out": edges_out, "empty_vectors_out": empty,
            "removed_by_reason": dict(sorted(by_reason.items()))}


def run_derived(derived, output, includes, superseded, params, web_prefixes, scholarly, stop, drop_empty, min_context,
                min_field_terms, degenerate_below, max_mib, scope="web"):
    if scope not in ("web", "all"):
        raise ValueError("scope must be web or all")
    output = Path(output)
    if output.exists():
        raise ValueError(f"Output {output} already exists")
    names = md.select_sources(derived, includes, superseded)
    if not names:
        raise ValueError("No sources selected")
    max_bytes = int(max_mib * 1024 * 1024)
    feats = collect_features(derived, names, params, web_prefixes, scholarly)
    boiler = flag_boilerplate(feats, params)
    report = {"mode": "derived", "params": dict(params, drop_empty_vectors=drop_empty, min_context_size=min_context,
                                                  min_field_terms=min_field_terms, web_prefixes=list(web_prefixes),
                                                  reference_runs=sorted(reference_runs(names, web_prefixes, scholarly)), scope=scope,
                                                  stoplist_terms=len(stop)),
              "sources": {}, "fields": [], "omitted_fields": [], "untouched_runs": [], "distribution": distribution_report(feats, params),
              "borderline_kept": borderline({t: f for t, f in feats.items() if t not in boiler and t not in stop}, params),
              "boilerplate_terms": len(boiler), "raw_text_retained": False}
    output.mkdir(parents=True)
    try:
        with (output / "filtered-terms.tsv").open("w", encoding="utf-8", newline="") as tf:
            tw = csv.writer(tf, delimiter="\t", lineterminator="\n")
            tw.writerow(["term", "run", "field", "reason", "evidence"])
            for name in names:
                src = md.load_source(derived, name)
                report["sources"][name] = {"graph_manifest_sha256": src["sha256"], "skipped": src["skipped"],
                                           "web": is_web(name, web_prefixes),
                                           "reference": name in reference_runs(names, web_prefixes, scholarly)}
                if scope == "web" and not is_web(name, web_prefixes):
                    report["untouched_runs"].append(name)  # left as is in derived/, not copied
                    continue
                manifest = json.loads((Path(derived) / name / "graph-manifest.json").read_text(encoding="utf-8"))
                rows = {}
                for key, directory in sorted(src["fields"].items()):
                    n_in = sum(1 for _ in md.read_tsv(directory / "nodes.tsv", md.NODE_HEADER))
                    if n_in < degenerate_below:
                        report.setdefault("degenerate_fields", []).append({"run": name, "field": key, "terms": n_in})
                    if n_in < min_field_terms:
                        report["omitted_fields"].append({"run": name, "field": key, "terms": n_in})
                        continue
                    row = filter_field(directory, output / name / key, boiler, stop, drop_empty, min_context,
                                       max_bytes, name, key, tw)
                    row["web"] = is_web(name, web_prefixes)
                    rows[key] = row
                    report["fields"].append(row)
                for entry in manifest.get("fields", []):
                    key = md.field_key(entry)
                    if key in rows:
                        entry.update(nodes=rows[key]["nodes_out"], edges=rows[key]["edges_out"],
                                     nonempty_vectors=rows[key]["nodes_out"] - rows[key]["empty_vectors_out"])
                manifest["fields"] = [e for e in manifest.get("fields", []) if md.field_key(e) in rows]
                manifest["filtered_by"] = "filter_terms.py"
                (output / name).mkdir(exist_ok=True)
                (output / name / "graph-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        finish_report(output, report)
    except BaseException:
        shutil.rmtree(output, ignore_errors=True)
        raise
    return report


def finish_report(output, report):
    totals, scopes = Counter(), Counter()
    for row in report["fields"]:
        for k, v in row["removed_by_reason"].items():
            totals[k] += v
            scopes["web_runs" if row.get("web", True) else "non_web_runs"] += v
    report["removed_by_scope_total"] = dict(sorted(scopes.items()))
    report["removed_by_reason_total"] = dict(sorted(totals.items()))
    report["nodes_in"] = sum(r["nodes_in"] for r in report["fields"])
    report["nodes_out"] = sum(r["nodes_out"] for r in report["fields"])
    removed = Counter()
    for line in (Path(output) / "filtered-terms.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        removed[line.split("\t")[0]] += 1
    report["top_removed_terms"] = [{"term": t, "fields_removed_from": n}
                                   for t, n in sorted(removed.items(), key=lambda kv: (-kv[1], kv[0]))[:40]]
    (Path(output) / "filter-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def run_merged(merged, output, params, web_prefixes, scholarly, stop, drop_empty, min_context, max_mib):
    """Filter a merge_derived.py vectors-mode output using its vector-sources.jsonl audit trail."""
    merged, output = Path(merged), Path(output)
    if output.exists():
        raise ValueError(f"Output {output} already exists")
    max_bytes = int(max_mib * 1024 * 1024)
    if (merged / "vectors.jsonl").is_file():
        fields = {"(global)": merged}
    else:
        fields = {p.name: p for p in sorted(merged.iterdir()) if (p / "vectors.jsonl").is_file()}
    if not fields:
        raise ValueError("No vectors.jsonl found in --merged")
    stats = {}
    for key, directory in fields.items():
        audit = directory / "vector-sources.jsonl"
        if not audit.is_file():
            continue
        for line in audit.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            s = stats.setdefault(row["term"], [set(), set(), set()])
            s[1].add(key.partition("--")[0] if key != "(global)" else "")
            for src in row.get("sources", ()):
                s[0].add(src["source"])
                if is_web(src["source"], web_prefixes):
                    s[2].add(src["source"])
            for fld in row.get("fields", ()):
                s[1].add(fld["field"].partition("--")[0])
    boiler = {}
    for term, (runs, secs, web) in sorted(stats.items()):
        sch = {r for r in runs if not is_web(r, web_prefixes)}
        if (len(runs) >= params["min_runs"] and len(secs) >= params["min_sectors"] and len(web) >= params["min_web_runs"]
                and not sch):
            boiler[term] = f"runs={len(runs)};sectors={len(secs)};web_runs={len(web)};non_web_runs=0"
    report = {"mode": "merged", "params": dict(params, drop_empty_vectors=drop_empty, min_context_size=min_context,
                                               note="no rates in merged mode: web_decile and scholarly_max unused"),
              "fields": [], "boilerplate_terms": len(boiler), "raw_text_retained": False}
    output.mkdir(parents=True)
    try:
        with (output / "filtered-terms.tsv").open("w", encoding="utf-8", newline="") as tf:
            tw = csv.writer(tf, delimiter="\t", lineterminator="\n")
            tw.writerow(["term", "run", "field", "reason", "evidence"])
            for key, directory in fields.items():
                reasons = {}
                for term, ctx in md.read_vectors(directory / "vectors.jsonl"):
                    if term in stop:
                        reasons[term] = ("stoplist", "stoplist")
                    elif term in boiler:
                        reasons[term] = ("boilerplate", boiler[term])
                removed = set(reasons)
                threshold = max(min_context or 0, 1 if drop_empty else 0)
                if threshold:
                    for term, ctx in md.read_vectors(directory / "vectors.jsonl"):
                        size = sum(k not in removed for k in ctx)
                        if term not in removed and size < threshold:
                            reasons[term] = ("empty_vector" if size == 0 else "small_context",
                                             f"context_size={size};threshold={threshold}")
                    removed = set(reasons)
                out = output if key == "(global)" else output / key
                out.mkdir(parents=True, exist_ok=True)
                vin, vout, empty = write_vector_file(directory / "vectors.jsonl", out / "vectors.jsonl", removed)
                audit = directory / "vector-sources.jsonl"
                if audit.is_file():
                    with audit.open(encoding="utf-8") as fin, (out / "vector-sources.jsonl").open("w", encoding="utf-8") as fo:
                        for line in fin:
                            if json.loads(line)["term"] not in removed:
                                fo.write(line)
                for name in ("vectors.jsonl", "vector-sources.jsonl"):
                    if (out / name).is_file():
                        md.check_size(out / name, max_bytes)
                for term in sorted(reasons):
                    tw.writerow([term, "(merged)", key, *reasons[term]])
                report["fields"].append({"run": "(merged)", "field": key, "nodes_in": vin, "nodes_out": vout,
                                         "edges_in": 0, "edges_out": 0, "empty_vectors_out": empty,
                                         "removed_by_reason": dict(sorted(Counter(k for k, _ in reasons.values()).items()))})
        finish_report(output, report)
    except BaseException:
        shutil.rmtree(output, ignore_errors=True)
        raise
    return report


def main():
    here = Path(__file__).resolve().parent
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--derived", type=Path)
    src.add_argument("--merged", type=Path)
    p.add_argument("--include", action="append")
    p.add_argument("--superseded", type=Path, default=here / "derived-superseded.txt")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--min-runs", type=int, default=DEFAULTS["min_runs"], help="B: distinct source runs (default 3)")
    p.add_argument("--min-sectors", type=int, default=DEFAULTS["min_sectors"], help="S: distinct sectors (default 3)")
    p.add_argument("--min-web-sectors", type=int, default=DEFAULTS["min_web_sectors"],
                   help="WS: distinct sectors among the web runs where the term is top-decile (default 3)")
    p.add_argument("--scope", choices=["web", "all"], default="web",
                   help="web (default): remove only from web runs, leave other runs untouched; all: remove everywhere")
    p.add_argument("--min-web-runs", type=int, default=DEFAULTS["min_web_runs"],
                   help="W: web runs where the term is in a field's top decile (default 3)")
    p.add_argument("--web-decile", type=float, default=DEFAULTS["web_decile"], help="rate fraction for 'top decile' (default 0.9)")
    p.add_argument("--scholarly-max", type=float, default=DEFAULTS["scholarly_max"],
                   help="P: reference runs must be absent or below this rate fraction (default 0.8)")
    p.add_argument("--web-prefix", action="append", help="run name prefix of web-crawled runs (default wayback-, commoncrawl-)")
    p.add_argument("--scholarly-run", action="append", help="reference run name, repeatable (default: every selected non-web run)")
    p.add_argument("--stoplist", type=Path)
    p.add_argument("--drop-empty-vectors", action="store_true")
    p.add_argument("--min-context-size", type=int, default=0)
    p.add_argument("--min-field-terms", type=int, default=0, help="omit fields with fewer terms (default 0: keep all)")
    p.add_argument("--degenerate-below", type=int, default=50, help="list fields under this many terms in the report")
    p.add_argument("--max-mib", type=float, default=95)
    a = p.parse_args()
    params = {"min_runs": a.min_runs, "min_sectors": a.min_sectors, "min_web_runs": a.min_web_runs, "min_web_sectors": a.min_web_sectors,
              "web_decile": a.web_decile, "scholarly_max": a.scholarly_max}
    web_prefixes = tuple(a.web_prefix or WEB_PREFIXES)
    scholarly = tuple(a.scholarly_run or ())
    stop = read_stoplist(a.stoplist) if a.stoplist else set()
    start = time.time()
    try:
        if a.derived:
            superseded = md.read_superseded(a.superseded) if a.superseded.is_file() else []
            r = run_derived(a.derived, a.output, a.include, superseded, params, web_prefixes, scholarly, stop,
                            a.drop_empty_vectors, a.min_context_size, a.min_field_terms, a.degenerate_below, a.max_mib,
                            a.scope)
        else:
            r = run_merged(a.merged, a.output, params, web_prefixes, scholarly, stop, a.drop_empty_vectors,
                           a.min_context_size, a.max_mib)
    except ValueError as exc:
        raise SystemExit(f"filter_terms: {exc}")
    print(f"filtered {len(r['fields'])} field graphs: {r['nodes_in']} -> {r['nodes_out']} nodes, removed "
          f"{r['removed_by_reason_total']}, {r['boilerplate_terms']} boilerplate terms, {time.time() - start:.1f}s")


if __name__ == "__main__":
    main()
