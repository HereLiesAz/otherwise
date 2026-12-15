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
    web_runs >= W        in at least W web runs (runs of scraped web pages, classified automatically, see below) its balanced_rate is
                         in the top decile of some field (fraction of that field's terms with a strictly lower rate
                         >= --web-decile);
    web_sectors >= WS    those top-decile web fields span at least WS distinct sectors (site furniture is high
                         across nearly all sectors; topical words concentrate in their own);
    reference_max < P    in the reference runs it is absent or its best rate fraction is below P. Reference runs
                         default to every selected run that is NOT web-crawled (scholarly and title corpora), so words
                         that are genuinely topical in a title or scholarly corpus ('business', 'story', 'love')
                         are kept; --scholarly-run NAME (repeatable) restricts the reference set.
  Web runs are classified from each run's recorded provenance, not its name: a document is a scraped page when its
  provenance records acquisition wayback/commoncrawl, a capture-style warc_id (<urn:...>, wayback:...), or used_fulltext true with a fulltext_url (publisher
  HTML); a run is web when at least --web-fraction (default 0.25) of its documents are. The run table (class, basis,
  evidence) is printed and stored in filter-report.json. --web-prefix and --scholarly-run override it; a run without a
  usable provenance.jsonl falls back to the wayback-/commoncrawl- name prefixes (basis fallback_name_prefix).
  By default (--scope web) a flagged term is removed only from web runs; every other run is left untouched and is not
  copied to the output. --scope all removes it from every selected run. In --merged mode no rates exist, so the rate
  conditions are replaced by: contributed by at least W web runs and by no non-web run.
- empty_vector: with --drop-empty-vectors, or small_context with --min-context-size N: the term's vector has fewer than N
  non-zero context entries after boilerplate terms are removed from contexts. Evaluated once; no cascade.
With --removed-output DIR (new dir) the complement is also written in the same layout: the removed terms' original node
rows, exactly the edges that were dropped, and the removed terms' original vector lines byte for byte, plus
removed-terms.tsv, removed-manifest.json and per-run graph-manifest.json (kind removed_terms), so filtered + removed ==
original per run and field. --removed-global adds global/: one cross-run set (summed document_frequency, one vector
per term summed from its unit vectors with equal weights and re-normalized, vector-sources.jsonl with where each term
was removed). Scope applies. Edges touching a removed term are dropped (their balanced_rate and context_ppmi are NOT recomputed). Vectors drop removed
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

OWN_NOTE = ("Induced subgraph on the removed terms: nodes are removed terms, edges are source edges with both endpoints "
            "removed (document_frequency and balanced_rate unchanged). Source graphs hold pair counts, not text, so own "
            "co-occurrence means pairs of removed terms that co-occurred within the source window. context_ppmi and vectors "
            "are RECOMPUTED on this subgraph with corpus_graph.render_graph's formula (marginals over the subgraph's edges "
            "from balanced_rate, positive PMI only, L2-normalized); they differ from the complement set's originals, which "
            "keep the source PPMI and vectors computed against all terms. Terms with no removed neighbour get an empty vector.")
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


WEB_ACQUISITIONS = ("wayback", "commoncrawl")
WEB_FRACTION = 0.25
# A real capture id: a WARC record urn (Common Crawl) or wayback:<timestamp>:<digest>. Other runs reuse the field as a shard key.
WARC_CAPTURE_PREFIXES = ("<urn:", "wayback:")


def classify_run(run_dir, web_fraction=WEB_FRACTION):
    """Classify a run from its provenance.jsonl: web when the share of scraped-page documents >= web_fraction.

    A document counts as a scraped web page when it records acquisition wayback/commoncrawl, or a warc_id that is a capture id (<urn:... or wayback:..., not the shard key other runs store there), or used_fulltext true with a fulltext_url (the text came from a fetched publisher HTML page).
    Abstract-only records, JATS XML (Europe PMC), arXiv/STM/title records and the title corpora record none of these.
    Returns (class, evidence) or None when the run has no usable provenance.
    """
    path = Path(run_dir) / "provenance.jsonl"
    if not path.is_file():
        return None
    total, via = 0, Counter()
    with path.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            doc = json.loads(line)
            total += 1
            if doc.get("acquisition") in WEB_ACQUISITIONS:
                via["acquisition"] += 1
            elif str(doc.get("warc_id", "")).startswith(WARC_CAPTURE_PREFIXES):
                via["warc_capture_id"] += 1
            elif str(doc.get("used_fulltext")).lower() == "true" and doc.get("fulltext_url"):
                via["used_fulltext"] += 1
    if not total:
        return None
    share = sum(via.values()) / total
    cls = "web" if share >= web_fraction else "reference"
    return cls, f"docs={total};scraped_share={share:.3f};via={dict(sorted(via.items()))};web_fraction={web_fraction}"


def classify_runs(derived, names, web_prefixes=(), scholarly=(), web_fraction=WEB_FRACTION):
    """Per run {class, basis, evidence}. Overrides win (--scholarly-run, --web-prefix), then provenance, then name prefix."""
    out = {}
    for name in names:
        if name in scholarly:
            out[name] = {"class": "reference", "basis": "override", "evidence": "--scholarly-run"}
        elif web_prefixes and is_web(name, web_prefixes):
            out[name] = {"class": "web", "basis": "override", "evidence": "--web-prefix"}
        else:
            meta = classify_run(Path(derived) / name, web_fraction)
            if meta:
                out[name] = {"class": meta[0], "basis": "metadata", "evidence": meta[1]}
            else:
                cls = "web" if is_web(name, WEB_PREFIXES) else "reference"
                out[name] = {"class": cls, "basis": "fallback_name_prefix",
                             "evidence": "no usable provenance.jsonl; matched default prefixes wayback-/commoncrawl-"
                             if cls == "web" else "no usable provenance.jsonl; no default prefix matched"}
    return out


def reference_runs(classes, scholarly):
    """Reference run names: the explicit --scholarly-run list, else every run classified as not web."""
    return set(scholarly) if scholarly else {n for n, c in classes.items() if c["class"] != "web"}


def collect_features(derived, names, params, classes, scholarly=()):
    """Pass 1: per term [runs_mask, sectors_mask, web_top_runs_mask, reference_max_fraction (-1 absent), web_top_sectors_mask]."""
    feats = {}
    sectors = {}
    refs = reference_runs(classes, scholarly)
    for i, name in enumerate(names):
        src = md.load_source(derived, name, ("nodes.tsv",))
        web, sch = classes[name]["class"] == "web", name in refs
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


def filter_field(src_dir, out_dir, boiler, stop, drop_empty, min_context, max_bytes, run, field, terms_writer,
                 removed_dir=None, removed_terms_writer=None, gacc=None, own_dir=None, own_total=None, lex=None):
    """Rewrite one field; returns its report row. With removed_dir, also write the complement (original rows)."""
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
        if removed_terms_writer:
            removed_terms_writer.writerow([term, run, field, kind, ev])
    by_reason = Counter(k for k, _ in reasons.values())
    row = {"run": run, "field": field, "nodes_in": len(nodes), "nodes_out": len(nodes) - len(removed),
           "edges_in": edges_in, "edges_out": edges_out, "empty_vectors_out": empty,
           "removed_by_reason": dict(sorted(by_reason.items()))}
    if removed_dir is not None:
        row.update(write_removed(src_dir, removed_dir, nodes, removed, reasons, max_bytes, run, field, gacc))
    if lex is not None:
        lex.add_field(src_dir, nodes, removed, reasons, boiler, stop, run, field)
    if own_dir is not None or own_total is not None:
        row.update(write_own(src_dir, own_dir, nodes, removed, max_bytes, own_total))
    return row


def induced_raw(src_dir, nodes, removed):
    """Raw sums (as merge_derived.finalize takes) of the subgraph induced on the removed terms of one field."""
    nd, nr, nw = defaultdict(int), defaultdict(float), defaultdict(float)
    ed, er, ew = defaultdict(int), defaultdict(float), defaultdict(float)
    for term, df, rate in nodes:
        if term in removed:
            nd[term] += int(df)
            nr[term] += float(rate)
            nw[term] += 1.0
    for a, b, df, rate, _ppmi in md.read_tsv(src_dir / "edges.tsv", md.EDGE_HEADER):
        if a in removed and b in removed:
            edge = (a, b) if a <= b else (b, a)
            ed[edge] += int(df)
            er[edge] += float(rate)
            ew[edge] += 1.0
    return nd, nr, nw, ed, er, ew


class Lexicon:
    """Accumulates, across runs and fields, every term the filter removes (whatever the reason)."""

    def __init__(self, classes):
        self.classes = classes
        self.terms = {}
        self.total = tuple(defaultdict(int if i in (0, 3) else float) for i in range(6))

    def add_field(self, src_dir, nodes, removed, reasons, boiler, stop, run, field):
        web = self.classes[run]["class"] == "web"
        sector = field.partition("--")[0]
        rows = {t: (int(df), float(r)) for t, df, r in nodes if t in removed}
        for term, (df, rate) in rows.items():
            e = self.terms.setdefault(term, {"reasons": set(), "where": [], "sectors": set(), "runs": set(), "df": 0,
                                             "web_rates": [], "ctx": {}, "sources": 0, "nonempty": 0})
            why = {reasons[term][0]}
            if term in stop:
                why.add("stoplist")
            if term in boiler:
                why.add("boilerplate")
            e["reasons"] |= why
            e["where"].append((run, field))
            e["sectors"].add(sector)
            e["runs"].add(run)
            e["df"] += df
            if web:
                e["web_rates"].append(rate)
        with (src_dir / "vectors.jsonl").open(encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                row = json.loads(line)
                if row["term"] not in rows:
                    continue
                e = self.terms[row["term"]]
                ctx = row.get("context") or {}
                e["sources"] += 1
                norm = math.sqrt(sum(v * v for v in ctx.values()))
                if norm:
                    e["nonempty"] += 1
                    for k, v in ctx.items():
                        e["ctx"][k] = e["ctx"].get(k, 0.0) + v / norm
        md.add_raw(self.total, induced_raw(src_dir, nodes, removed))

    def write(self, directory, feats, params, max_bytes, expected_terms, extra_manifest):
        """Write lexicon.tsv, graph/, original-vectors/ and lexicon-manifest.json; verify coverage."""
        missing = sorted(set(expected_terms) - set(self.terms))
        if missing or set(self.terms) != set(expected_terms):
            raise ValueError(f"Lexicon coverage failed: {len(missing)} filtered terms missing, e.g. {missing[:5]}")
        directory.mkdir(parents=True)
        n, e, v = md.finalize(self.total, 1)
        md.write_field(directory / "graph", n, e, v, max_bytes)
        (directory / "original-vectors").mkdir()
        original = {}
        with (directory / "original-vectors" / "vectors.jsonl").open("w", encoding="utf-8") as f, \
                (directory / "original-vectors" / "vector-sources.jsonl").open("w", encoding="utf-8") as g:
            for term in sorted(self.terms):
                t = self.terms[term]
                ctx = md.unit(t["ctx"])
                original[term] = bool(ctx)
                f.write(json.dumps({"term": term, "context": ctx}) + "\n")
                g.write(json.dumps({"term": term, "source_vectors": t["sources"], "nonempty_source_vectors": t["nonempty"],
                                    "removed_from": [{"run": r, "field": fl} for r, fl in sorted(t["where"])]}) + "\n")
        header = ["term", "reasons", "n_runs", "n_fields", "n_sectors", "document_frequency", "web_mean_rate",
                  "web_max_rate", "reference_max", "in_reference", "web_top_decile_runs", "web_top_decile_sectors",
                  "n_own_neighbours", "has_own_vector", "has_original_vector", "removed_from"]
        by_reason = Counter()
        own = original_only = no_vector = 0
        with (directory / "lexicon.tsv").open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\n")
            w.writerow(header)
            for term in sorted(self.terms):
                t = self.terms[term]
                feat = feats.get(term, [0, 0, 0, -1.0, 0])
                rates = t["web_rates"]
                where = sorted(t["where"])
                shown = ",".join(f"{r}:{fl}" for r, fl in where[:12]) + (f",+{len(where) - 12} more" if len(where) > 12 else "")
                neighbours = len(v.get(term, {}))
                has_own = neighbours > 0
                own += has_own
                original_only += (not has_own) and original[term]
                no_vector += (not has_own) and not original[term]
                for r in t["reasons"]:
                    by_reason[r] += 1
                w.writerow([term, ",".join(sorted(t["reasons"])), len(t["runs"]), len(set(where)), len(t["sectors"]),
                            t["df"], f"{sum(rates) / len(rates):.8f}" if rates else "", f"{max(rates):.8f}" if rates else "",
                            f"{feat[3]:.3f}" if feat[3] >= 0 else "", str(feat[3] >= 0).lower(), popcount(feat[2]),
                            popcount(feat[4]), neighbours, str(has_own).lower(), str(original[term]).lower(), shown])
        for name in ("lexicon.tsv", "original-vectors/vectors.jsonl", "original-vectors/vector-sources.jsonl"):
            md.check_size(directory / name, max_bytes)
        manifest = dict(extra_manifest)
        manifest.update({
            "kind": "filtered_term_lexicon", "raw_text_retained": False, "thresholds": params, "terms": len(self.terms),
            "terms_per_reason": dict(sorted(by_reason.items())), "terms_with_own_graph_vector": own,
            "terms_with_only_original_vector": original_only, "terms_without_any_vector": no_vector,
            "empty_original_vector_terms": sorted(t for t, ok in original.items() if not ok)[:200],
            "coverage": "lexicon.tsv, graph/nodes.tsv and original-vectors/vectors.jsonl each hold exactly the filter's "
                        f"distinct removed terms ({len(self.terms)}); verified at write time, the run fails otherwise.",
            "usage": "As a stoplist: read the term column of lexicon.tsv (filter with reasons, n_runs, web_top_decile_sectors). "
                     "As a cliche/commons source: weight terms by n_runs, n_sectors, web_mean_rate or document_frequency; "
                     "graph/vectors.jsonl gives each term's neighbours among the filtered terms and original-vectors/ its "
                     "context across all fields (every term has one; has_own_vector false means it is isolated in graph/). "
                     "load_lexicon(dir) in filter_terms.py loads all of it.",
            "files": {"lexicon.tsv": header, "graph/": "nodes.tsv, edges.tsv, vectors.jsonl: own co-occurrence graph of the "
                      "filtered terms, PPMI and vectors recomputed within it", "original-vectors/": "vectors.jsonl and "
                      "vector-sources.jsonl: sum of source unit vectors, equal weights, L2-renormalized"}})
        (directory / "lexicon-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        return manifest


def load_lexicon(path):
    """Load a --lexicon-output directory: {term: {reasons, n_runs, ..., own_vector, original_vector}}."""
    path = Path(path)
    out = {}
    ints = ("n_runs", "n_fields", "n_sectors", "document_frequency", "web_top_decile_runs", "web_top_decile_sectors",
            "n_own_neighbours")
    with (path / "lexicon.tsv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            entry = {k: int(row[k]) for k in ints}
            entry.update(reasons=row["reasons"].split(","),
                         web_mean_rate=float(row["web_mean_rate"]) if row["web_mean_rate"] else None,
                         web_max_rate=float(row["web_max_rate"]) if row["web_max_rate"] else None,
                         reference_max=float(row["reference_max"]) if row["reference_max"] else None,
                         in_reference=row["in_reference"] == "true", has_own_vector=row["has_own_vector"] == "true",
                         has_original_vector=row["has_original_vector"] == "true", removed_from=row["removed_from"])
            out[row["term"]] = entry
    for term, ctx in md.read_vectors(path / "graph" / "vectors.jsonl"):
        out[term]["own_vector"] = ctx
    for term, ctx in md.read_vectors(path / "original-vectors" / "vectors.jsonl"):
        out[term]["original_vector"] = ctx
    return out


def write_own(src_dir, own_dir, nodes, removed, max_bytes, own_total):
    """Induced subgraph on removed terms with PPMI and vectors recomputed as render_graph does (min_df 1)."""
    raw = induced_raw(src_dir, nodes, removed)
    if own_total is not None:
        md.add_raw(own_total, raw)
    out = {}
    if own_dir is not None:
        n, e, v = md.finalize(raw, 1)
        own_dir.parent.mkdir(parents=True, exist_ok=True)
        md.write_field(own_dir, n, e, v, max_bytes)
        out = {"own_nodes": len(n), "own_edges": len(e), "own_nonempty_vectors": sum(bool(x) for x in v.values())}
    return out


def write_removed(src_dir, removed_dir, nodes, removed, reasons, max_bytes, run, field, gacc):
    """Complement of the filtered copy: original node rows, dropped edges and original vector lines."""
    removed_dir.mkdir(parents=True)
    rates = {}
    with (removed_dir / "nodes.tsv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(md.NODE_HEADER)
        for r in nodes:
            if r[0] in removed:
                w.writerow(r)
                rates[r[0]] = (int(r[1]), float(r[2]))
    edges_removed = 0
    with (removed_dir / "edges.tsv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(md.EDGE_HEADER)
        for row in md.read_tsv(src_dir / "edges.tsv", md.EDGE_HEADER):
            if row[0] in removed or row[1] in removed:
                edges_removed += 1
                w.writerow(row)
    nonempty = 0
    with (src_dir / "vectors.jsonl").open(encoding="utf-8") as fin, \
            (removed_dir / "vectors.jsonl").open("w", encoding="utf-8", newline="") as fout:
        for line in fin:
            if not line.strip():
                continue
            row = json.loads(line)
            if row["term"] not in removed:
                continue
            fout.write(line if line.endswith("\n") else line + "\n")  # original bytes
            ctx = row.get("context") or {}
            nonempty += bool(ctx)
            if gacc is not None:
                entry = gacc.setdefault(row["term"], {"ctx": {}, "df": 0, "rate": 0.0, "contrib": []})
                norm = math.sqrt(sum(v * v for v in ctx.values()))
                for k, v in ctx.items():
                    entry["ctx"][k] = entry["ctx"].get(k, 0.0) + v / norm
                df, rate = rates[row["term"]]
                entry["df"] += df
                entry["rate"] += rate
                entry["contrib"].append({"run": run, "field": field, "document_frequency": df,
                                         "reason": reasons[row["term"]][0]})
    for name in ("nodes.tsv", "edges.tsv", "vectors.jsonl"):
        md.check_size(removed_dir / name, max_bytes)
    return {"nodes_removed": len(removed), "edges_removed": edges_removed, "removed_nonempty_vectors": nonempty}


def write_removed_global(directory, gacc, max_bytes):
    """One cross-run set: summed df, one renormalized summed vector per term, and where it was removed from."""
    directory.mkdir(parents=True)
    with (directory / "nodes.tsv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(md.NODE_HEADER)
        w.writerows((t, e["df"], f"{e['rate'] / len(e['contrib']):.8f}") for t, e in sorted(gacc.items()))
    with (directory / "vectors.jsonl").open("w", encoding="utf-8") as f, \
            (directory / "vector-sources.jsonl").open("w", encoding="utf-8") as g:
        for term, e in sorted(gacc.items()):
            f.write(json.dumps({"term": term, "context": md.unit(e["ctx"])}) + "\n")
            g.write(json.dumps({"term": term, "document_frequency": e["df"], "n_contributions": len(e["contrib"]),
                                "contributions": e["contrib"]}) + "\n")
    for name in ("nodes.tsv", "vectors.jsonl", "vector-sources.jsonl"):
        md.check_size(directory / name, max_bytes)


def run_derived(derived, output, includes, superseded, params, web_prefixes, scholarly, stop, drop_empty, min_context,
                min_field_terms, degenerate_below, max_mib, scope="web", removed_output=None, removed_global=False,
                removed_own_output=None, removed_own_global=None, web_fraction=WEB_FRACTION, lexicon_output=None):
    if scope not in ("web", "all"):
        raise ValueError("scope must be web or all")
    output = Path(output)
    if output.exists():
        raise ValueError(f"Output {output} already exists")
    removed_output = Path(removed_output) if removed_output else None
    if removed_global and not removed_output:
        raise ValueError("--removed-global needs --removed-output")
    if removed_output and (removed_output.exists() or removed_output.resolve() == output.resolve()
                           or output.resolve() in removed_output.resolve().parents):
        raise ValueError(f"Removed output {removed_output} already exists or lies inside the output")
    own_output = Path(removed_own_output) if removed_own_output else None
    own_global = Path(removed_own_global) if removed_own_global else None
    lexicon_dir = Path(lexicon_output) if lexicon_output else None
    extra = [p for p in (removed_output, own_output, own_global, lexicon_dir) if p]
    for p in extra:
        if p.exists():
            raise ValueError(f"{p} already exists")
    if len({p.resolve() for p in extra + [output]}) != len(extra) + 1 or any(
            output.resolve() in p.resolve().parents for p in extra):
        raise ValueError("Output directories must be distinct and not nested in the filtered output")
    names = md.select_sources(derived, includes, superseded)
    if not names:
        raise ValueError("No sources selected")
    max_bytes = int(max_mib * 1024 * 1024)
    classes = classify_runs(derived, names, web_prefixes, scholarly, web_fraction)
    feats = collect_features(derived, names, params, classes, scholarly)
    lex = Lexicon(classes) if lexicon_dir else None
    omitted_terms = set()
    boiler = flag_boilerplate(feats, params)
    report = {"mode": "derived", "params": dict(params, drop_empty_vectors=drop_empty, min_context_size=min_context,
                                                  min_field_terms=min_field_terms, web_prefixes_override=list(web_prefixes), web_fraction=web_fraction,
                                                  reference_runs=sorted(reference_runs(classes, scholarly)), scope=scope,
                                                  stoplist_terms=len(stop)),
              "sources": {}, "run_classification": classes, "fields": [], "omitted_fields": [], "untouched_runs": [], "distribution": distribution_report(feats, params),
              "borderline_kept": borderline({t: f for t, f in feats.items() if t not in boiler and t not in stop}, params),
              "boilerplate_terms": len(boiler), "raw_text_retained": False}
    output.mkdir(parents=True)
    gacc = {} if removed_global else None
    own_total = tuple(defaultdict(int if i in (0, 3) else float) for i in range(6)) if own_global else None
    for p in (own_output,):
        if p:
            p.mkdir(parents=True)
    rf = None
    try:
        if removed_output:
            removed_output.mkdir(parents=True)
            rf = (removed_output / "removed-terms.tsv").open("w", encoding="utf-8", newline="")
            rw = csv.writer(rf, delimiter="\t", lineterminator="\n")
            rw.writerow(["term", "run", "field", "reason", "evidence"])
        else:
            rw = None
        with (output / "filtered-terms.tsv").open("w", encoding="utf-8", newline="") as tf:
            tw = csv.writer(tf, delimiter="\t", lineterminator="\n")
            tw.writerow(["term", "run", "field", "reason", "evidence"])
            for name in names:
                src = md.load_source(derived, name)
                report["sources"][name] = {"graph_manifest_sha256": src["sha256"], "skipped": src["skipped"],
                                           "web": classes[name]["class"] == "web",
                                           "reference": name in reference_runs(classes, scholarly)}
                if scope == "web" and classes[name]["class"] != "web":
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
                        nodes_all = list(md.read_tsv(directory / "nodes.tsv", md.NODE_HEADER))
                        every = {t for t, _, _ in nodes_all}
                        tiny = {t: ("tiny_field", f"field_terms={n_in};min_field_terms={min_field_terms}") for t in every}
                        for term in sorted(every):
                            tw.writerow([term, name, key, *tiny[term]])
                        omitted_terms |= every
                        if lex is not None:
                            lex.add_field(directory, nodes_all, every, tiny, boiler, stop, name, key)
                        continue
                    row = filter_field(directory, output / name / key, boiler, stop, drop_empty, min_context,
                                       max_bytes, name, key, tw,
                                       removed_output / name / key if removed_output else None, rw, gacc,
                                       own_output / name / key if own_output else None, own_total, lex)
                    row["web"] = classes[name]["class"] == "web"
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
                if removed_output:
                    rm = json.loads((Path(derived) / name / "graph-manifest.json").read_text(encoding="utf-8"))
                    for entry in rm.get("fields", []):
                        key = md.field_key(entry)
                        if key in rows:
                            entry.update(nodes=rows[key]["nodes_removed"], edges=rows[key]["edges_removed"],
                                         nonempty_vectors=rows[key]["removed_nonempty_vectors"])
                    rm["fields"] = [e for e in rm.get("fields", []) if md.field_key(e) in rows]
                    rm.update(kind="removed_terms", filtered_by="filter_terms.py", raw_text_retained=False)
                    (removed_output / name).mkdir(exist_ok=True)
                    (removed_output / name / "graph-manifest.json").write_text(json.dumps(rm, indent=2) + "\n", encoding="utf-8")
        if lexicon_dir:
            expected = set(omitted_terms)
            for line in (output / "filtered-terms.tsv").read_text(encoding="utf-8").splitlines()[1:]:
                expected.add(line.split("\t")[0])
            lex_manifest = lex.write(lexicon_dir, feats, report["params"], max_bytes, expected,
                                     {"run_classification": classes, "sources": report["sources"], "scope": scope,
                                      "boilerplate_terms_flagged": len(boiler)})
            report["lexicon"] = {k: lex_manifest[k] for k in ("terms", "terms_per_reason", "terms_with_own_graph_vector",
                                                              "terms_with_only_original_vector", "terms_without_any_vector")}
        if own_output:
            for name in sorted({r["run"] for r in report["fields"]}):
                rm = json.loads((Path(derived) / name / "graph-manifest.json").read_text(encoding="utf-8"))
                rows_ = {r["field"]: r for r in report["fields"] if r["run"] == name}
                for entry in rm.get("fields", []):
                    key = md.field_key(entry)
                    if key in rows_:
                        entry.update(nodes=rows_[key]["own_nodes"], edges=rows_[key]["own_edges"],
                                     nonempty_vectors=rows_[key]["own_nonempty_vectors"])
                rm["fields"] = [e for e in rm.get("fields", []) if md.field_key(e) in rows_]
                rm.update(kind="removed_terms_own_cooccurrence", filtered_by="filter_terms.py", raw_text_retained=False)
                (own_output / name / "graph-manifest.json").write_text(json.dumps(rm, indent=2) + "\n", encoding="utf-8")
            own_manifest = {"kind": "removed_terms_own_cooccurrence", "raw_text_retained": False,
                            "thresholds": report["params"], "scope": scope, "sources": report["sources"],
                            "method": OWN_NOTE, "fields": [{k: r[k] for k in ("run", "field", "own_nodes", "own_edges",
                                                                          "own_nonempty_vectors")} for r in report["fields"]],
                            "nodes_total": sum(r["own_nodes"] for r in report["fields"]),
                            "edges_total": sum(r["own_edges"] for r in report["fields"])}
            (own_output / "removed-own-manifest.json").write_text(json.dumps(own_manifest, indent=2) + "\n", encoding="utf-8")
        if own_global:
            n, e, v = md.finalize(own_total, 1)
            own_global.mkdir(parents=True)
            md.write_field(own_global, n, e, v, max_bytes)
            gm = {"kind": "removed_terms_own_cooccurrence", "scope_of_union": "every run and field processed",
                  "raw_text_retained": False, "thresholds": report["params"], "scope": scope, "sources": report["sources"],
                  "method": OWN_NOTE + " Global: document_frequency summed per node and edge; balanced_rate is the mean "
                            "over contributing (run, field) graphs; PPMI and vectors recomputed on the combined subgraph "
                            "as merge_derived graph mode does.",
                  "nodes": len(n), "edges": len(e), "nonempty_vectors": sum(bool(x) for x in v.values()),
                  "vector_method": md.VECTOR_METHOD}
            (own_global / "removed-own-manifest.json").write_text(json.dumps(gm, indent=2) + "\n", encoding="utf-8")
        if removed_output:
            rf.close()
            rf = None
            if removed_global:
                write_removed_global(removed_output / "global", gacc, max_bytes)
            removed_manifest = {
                "kind": "removed_terms", "raw_text_retained": False, "thresholds": report["params"],
                "scope": scope, "sources": report["sources"], "untouched_runs": report["untouched_runs"],
                "partition": "For every run and field processed, filtered nodes/edges plus these nodes/edges equal the "
                             "source nodes/edges exactly (no row lost or duplicated). Vectors here are the removed terms' "
                             "original source lines, unchanged; the filtered copy holds the re-normalized rest.",
                "removed_global": bool(removed_global),
                "fields": [{k: r[k] for k in ("run", "field", "nodes_in", "nodes_removed", "edges_in", "edges_removed",
                                              "removed_nonempty_vectors", "removed_by_reason")} for r in report["fields"]],
                "nodes_removed_total": sum(r["nodes_removed"] for r in report["fields"]),
                "edges_removed_total": sum(r["edges_removed"] for r in report["fields"]),
            }
            if removed_global:
                removed_manifest["global_terms"] = len(gacc)
            (removed_output / "removed-manifest.json").write_text(json.dumps(removed_manifest, indent=2) + "\n", encoding="utf-8")
            report["removed_output_written"] = True
        finish_report(output, report)
    except BaseException:
        if rf:
            rf.close()
        shutil.rmtree(output, ignore_errors=True)
        for p in extra:
            shutil.rmtree(p, ignore_errors=True)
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
    p.add_argument("--removed-output", type=Path,
                   help="new dir: the complement of the filtered copy (removed terms' own graphs and vectors)")
    p.add_argument("--removed-own-output", type=Path,
                   help="new dir: per run and field, the subgraph induced on the removed terms with PPMI/vectors recomputed")
    p.add_argument("--removed-own-global", type=Path,
                   help="new dir: one cross-run induced graph of the removed terms (the boilerplate co-occurrence graph)")
    p.add_argument("--lexicon-output", type=Path,
                   help="new dir: one self-contained lexicon of EVERY filtered term (any reason): lexicon.tsv, own graph, original vectors")
    p.add_argument("--removed-global", action="store_true", help="with --removed-output: also one cross-run set under global/")
    p.add_argument("--min-web-runs", type=int, default=DEFAULTS["min_web_runs"],
                   help="W: web runs where the term is in a field's top decile (default 3)")
    p.add_argument("--web-decile", type=float, default=DEFAULTS["web_decile"], help="rate fraction for 'top decile' (default 0.9)")
    p.add_argument("--scholarly-max", type=float, default=DEFAULTS["scholarly_max"],
                   help="P: reference runs must be absent or below this rate fraction (default 0.8)")
    p.add_argument("--web-prefix", action="append",
                   help="override: runs with this name prefix are web runs (default: classify automatically from provenance)")
    p.add_argument("--web-fraction", type=float, default=WEB_FRACTION,
                   help="a run is web when at least this share of its documents are scraped pages (default 0.25)")
    p.add_argument("--scholarly-run", action="append", help="override: reference run name, repeatable (default: every run not classified web)")
    p.add_argument("--stoplist", type=Path)
    p.add_argument("--drop-empty-vectors", action="store_true")
    p.add_argument("--min-context-size", type=int, default=0)
    p.add_argument("--min-field-terms", type=int, default=0, help="omit fields with fewer terms (default 0: keep all)")
    p.add_argument("--degenerate-below", type=int, default=50, help="list fields under this many terms in the report")
    p.add_argument("--max-mib", type=float, default=95)
    a = p.parse_args()
    params = {"min_runs": a.min_runs, "min_sectors": a.min_sectors, "min_web_runs": a.min_web_runs, "min_web_sectors": a.min_web_sectors,
              "web_decile": a.web_decile, "scholarly_max": a.scholarly_max}
    web_prefixes = tuple(a.web_prefix or ())
    scholarly = tuple(a.scholarly_run or ())
    stop = read_stoplist(a.stoplist) if a.stoplist else set()
    start = time.time()
    try:
        if a.derived:
            superseded = md.read_superseded(a.superseded) if a.superseded.is_file() else []
            r = run_derived(a.derived, a.output, a.include, superseded, params, web_prefixes, scholarly, stop,
                            a.drop_empty_vectors, a.min_context_size, a.min_field_terms, a.degenerate_below, a.max_mib,
                            a.scope, a.removed_output, a.removed_global,
                            a.removed_own_output, a.removed_own_global, a.web_fraction, a.lexicon_output)
        else:
            if a.removed_output or a.removed_own_output or a.removed_own_global or a.lexicon_output:
                raise ValueError("--removed-output, --removed-own-output and --removed-own-global are not supported with --merged")
            r = run_merged(a.merged, a.output, params, web_prefixes or WEB_PREFIXES, scholarly, stop, a.drop_empty_vectors,
                           a.min_context_size, a.max_mib)
    except ValueError as exc:
        raise SystemExit(f"filter_terms: {exc}")
    if "run_classification" in r:
        for n, c in sorted(r["run_classification"].items()):
            print(f"run {n}\t{c['class']}\t{c['basis']}\t{c['evidence']}")
    print(f"filtered {len(r['fields'])} field graphs: {r['nodes_in']} -> {r['nodes_out']} nodes, removed "
          f"{r['removed_by_reason_total']}, {r['boilerplate_terms']} boilerplate terms, {time.time() - start:.1f}s")


if __name__ == "__main__":
    main()
