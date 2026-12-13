#!/usr/bin/env python3
"""Merge already-built per-source graphs under derived/ across sources, per (sector, field).

Two modes. `--mode vectors` (default) never touches a graph: each term's vector is the weighted sum of that term's own
unit vector from every source's vectors.jsonl for the field, L2-renormalised, with a per-term audit trail
(vector-sources.jsonl) and vector-manifest.json; no nodes.tsv or edges.tsv are written, and any vector can be
recomputed from the untouched source graphs. `--global DIR` then sums each term's per-field vectors (field vectors,
equal weight per field, or by field document count with `--weighting documents`) into one vector per term.
`--mode graph` is the legacy behaviour described next.

Inputs are graphs only (nodes.tsv, edges.tsv, per-source graph-manifest.json); no text exists here or is read. Source
field graphs are grouped by their directory name (`sector--field`, also `benchmark--crossbee`). For each key, one field
at a time, every source's graph is read, merged in dictionaries, written and freed, so memory is bounded by the largest
single field. Node and edge `document_frequency` are summed. `balanced_rate` is the mean of each contributing source's
rate (`--weighting equal`) or the mean weighted by that source's document count for the field (`--weighting documents`).
Context PPMI and L2-normalised sparse vectors are then recomputed exactly as corpus_graph.render_graph does, from the
combined edge rates (marginals over kept edges, positive pmi only). Only terms and edges whose summed document_frequency
is at least `--min-df`, with both endpoints kept, are written. Output layout and column headers equal render_graph's;
graph-manifest.json adds `sources`, `weighting`, `limitations`, and merged-sources.json records each source manifest's
sha256 so the merge is reproducible.

`--global DIR` additionally writes ONE graph (nodes.tsv, edges.tsv, vectors.jsonl, graph-manifest.json directly in DIR)
with one vector per term across all fields. Every source field graph is a contributor: df is summed, rates are
averaged over contributors, PPMI and vectors are recomputed the same way. benchmark--* fields are left out unless
`--global-include-benchmark`. The single vector blends a term's senses across fields.

Known limitations (also recorded under `limitations` in the manifest):
- Each source applied its own min_df before saving. A term or edge that fell below min_df in every source, but whose
  sum would pass, is absent, so summed document_frequency values are lower bounds for such terms.
- A document counted in two sources (for example the same page in Wayback and Common Crawl) is counted twice; nothing
  here can detect it, because only counts survive.
- An edge or term missing from one source contributes to the mean only through sources that contain it (absence is not
  treated as rate zero, since it may only mean below that source's min_df).
"""
import argparse
import csv
import hashlib
import json
import math
import shutil
import sys
import time
from collections import defaultdict
from pathlib import Path

LIMITATIONS = [
    "Each source applied its own min_df before saving; terms or edges below min_df in every source but passing in the "
    "sum are absent, so summed document_frequency values are lower bounds for such terms.",
    "A document counted in two sources (e.g. the same page in Wayback and Common Crawl) is counted twice.",
    "balanced_rate is the mean over the sources that contain the term or edge; absence is not treated as zero.",
]
GLOBAL_LIMITATIONS = [
    "A term's single global vector blends its senses across fields; the per-field vectors remain the sense-specific ones.",
    "Global rates are the mean over contributing source field graphs (document counts weight them under "
    "--weighting documents); the same min_df and double-counting caveats apply, and benchmark fields are excluded "
    "unless --global-include-benchmark is given.",
]
VECTOR_METHOD = "L2-normalized sparse positive-PMI weighted context adjacency"
NODE_HEADER = ["term", "document_frequency", "balanced_rate"]
EDGE_HEADER = ["left", "right", "document_frequency", "balanced_rate", "context_ppmi"]


def sha256_file(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_superseded(path):
    names = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            names.append(line)
    return names


def select_sources(derived, includes=None, superseded=()):
    """Return sorted source names: the explicit includes, else every graph directory not superseded."""
    derived = Path(derived)
    available = sorted(p.name for p in derived.iterdir() if (p / "graph-manifest.json").is_file())
    if includes:
        chosen = sorted(set(includes))
        for name in chosen:
            if name not in available:
                raise ValueError(f"No graph-manifest.json in derived/{name}")
        return chosen
    return [n for n in available if n not in set(superseded)]


def field_key(entry):
    """Directory name for a manifest field entry (older manifests have no separate sector)."""
    field = entry["field"]
    return f"{entry['sector']}--{field}" if entry.get("sector") and "--" not in field else field


def load_source(derived, name, required=("nodes.tsv", "edges.tsv")):
    directory = Path(derived) / name
    manifest_path = directory / "graph-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    docs = {field_key(e): e.get("documents") for e in manifest.get("fields", [])}
    usable, skipped = {}, []
    for sub in sorted(p for p in directory.iterdir() if p.is_dir()):
        if all((sub / r).is_file() for r in required):
            usable[sub.name] = sub
        else:
            skipped.append(f"{name}/{sub.name}")
    return {"name": name, "manifest": manifest, "sha256": sha256_file(manifest_path),
            "docs": docs, "fields": usable, "skipped": skipped}


def read_tsv(path, header):
    with Path(path).open(encoding="utf-8", newline="") as f:
        reader = csv.reader(f, delimiter="\t")
        first = next(reader, None)
        if first != header:
            raise ValueError(f"Unexpected header in {path}: {first}")
        yield from reader


def accumulate_field(key, sources, weighting):
    """Read one field from every source; returns raw sums (nd, nr, nw, ed, er, ew), documents, used source names."""
    nd, nr, nw = defaultdict(int), defaultdict(float), defaultdict(float)
    ed, er, ew = defaultdict(int), defaultdict(float), defaultdict(float)
    documents, used = 0, []
    for src in sources:
        directory = src["fields"].get(key)
        if directory is None:
            continue
        docs = src["docs"].get(key)
        if weighting == "documents":
            if not docs:
                raise ValueError(f"{src['name']}/{key}: no document count for documents weighting")
            weight = float(docs)
        else:
            weight = 1.0
        used.append(src["name"])
        documents += docs or 0
        for term, df, rate in read_tsv(directory / "nodes.tsv", NODE_HEADER):
            nd[term] += int(df)
            nr[term] += weight * float(rate)
            nw[term] += weight
        for a, b, df, rate, _ppmi in read_tsv(directory / "edges.tsv", EDGE_HEADER):
            edge = (a, b) if a <= b else (b, a)
            ed[edge] += int(df)
            er[edge] += weight * float(rate)
            ew[edge] += weight
    return (nd, nr, nw, ed, er, ew), documents, used


def finalize(raw, min_df):
    """Apply min_df, then recompute rates, PPMI and vectors as render_graph does: (nodes, edges, vectors)."""
    nd, nr, nw, ed, er, ew = raw
    vocab = {t for t, n in nd.items() if n >= min_df}
    kept = {e: n for e, n in ed.items() if n >= min_df and e[0] in vocab and e[1] in vocab}
    rate = {e: er[e] / ew[e] for e in kept}
    marginal = defaultdict(float)
    for (a, b), r in rate.items():
        marginal[a] += r
        marginal[b] += r
    total = sum(marginal.values())
    vectors = defaultdict(dict)
    ppmi = {}
    for a, b in kept:
        pmi = math.log(rate[a, b] * total / (marginal[a] * marginal[b]))
        if pmi > 0:
            vectors[a][b] = pmi
            vectors[b][a] = pmi
            ppmi[a, b] = pmi
    nodes = {t: (nd[t], nr[t] / nw[t]) for t in vocab}
    edges = {e: (kept[e], rate[e], ppmi.get(e, 0.0)) for e in kept}
    return nodes, edges, vectors


def merge_field(key, sources, weighting, min_df):
    """Merge one field across sources; returns (nodes, edges, vectors, documents, used_sources)."""
    raw, documents, used = accumulate_field(key, sources, weighting)
    return (*finalize(raw, min_df), documents, used)


def add_raw(total, raw):
    """Add one field's raw sums into the global accumulator (all sums are additive)."""
    for target, part in zip(total, raw):
        for k, v in part.items():
            target[k] += v


def write_field(directory, nodes, edges, vectors, max_bytes):
    directory.mkdir(exist_ok=True)
    with (directory / "nodes.tsv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(NODE_HEADER)
        w.writerows((t, nodes[t][0], f"{nodes[t][1]:.8f}") for t in sorted(nodes))
    with (directory / "edges.tsv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(EDGE_HEADER)
        w.writerows((a, b, edges[a, b][0], f"{edges[a, b][1]:.8f}", f"{edges[a, b][2]:.8f}") for a, b in sorted(edges))
    with (directory / "vectors.jsonl").open("w", encoding="utf-8") as f:
        for term in sorted(nodes):
            vector = vectors.get(term, {})
            norm = math.sqrt(sum(v * v for v in vector.values()))
            f.write(json.dumps({"term": term, "context": {k: round(v / norm, 8) for k, v in sorted(vector.items())}
                                if norm else {}}) + "\n")
    largest = 0
    for name in ("nodes.tsv", "edges.tsv", "vectors.jsonl"):
        size = (directory / name).stat().st_size
        largest = max(largest, size)
        if size > max_bytes:
            raise ValueError(f"{directory.name}/{name} is {size} bytes, over the {max_bytes} byte cap")
    return largest


def merge_graphs(derived, output, includes=None, superseded=(), min_df=2, weighting="equal", max_mib=95,
                 global_output=None, global_include_benchmark=False):
    """Legacy --mode graph: merge graphs (sum df, mean rates), recompute PPMI and vectors."""
    if min_df < 1:
        raise ValueError("min_df must be positive")
    if weighting not in ("equal", "documents"):
        raise ValueError("weighting must be equal or documents")
    output = Path(output)
    if output.exists():
        raise ValueError(f"Output {output} already exists")
    global_output = Path(global_output) if global_output else None
    if global_output and (global_output.exists() or global_output.resolve() == output.resolve()):
        raise ValueError(f"Global output {global_output} already exists")
    names = select_sources(derived, includes, superseded)
    if not names:
        raise ValueError("No sources selected")
    sources = [load_source(derived, n) for n in names]
    keys = sorted({k for s in sources for k in s["fields"]})
    if not keys:
        raise ValueError("No field graphs found in the selected sources")
    max_bytes = int(max_mib * 1024 * 1024)
    output.mkdir(parents=True)
    summaries, largest = [], 0
    total = tuple(defaultdict(int if i in (0, 3) else float) for i in range(6))
    global_fields = []
    if global_output:
        global_output.mkdir(parents=True)
    try:
        for key in keys:
            raw, documents, used = accumulate_field(key, sources, weighting)
            if global_output and (global_include_benchmark or not key.startswith("benchmark--")):
                add_raw(total, raw)
                global_fields.append(key)
            nodes, edges, vectors = finalize(raw, min_df)
            del raw
            largest = max(largest, write_field(output / key, nodes, edges, vectors, max_bytes))
            sector, _, field = key.partition("--")
            summaries.append({"sector": sector, "field": field, "documents": documents, "nodes": len(nodes),
                              "edges": len(edges), "nonempty_vectors": sum(bool(v) for v in vectors.values()),
                              "sources": used})
            del nodes, edges, vectors
        manifest = {
            "documents": sum(s["manifest"].get("documents", 0) for s in sources),
            "fields": summaries, "min_df": min_df, "weighting": weighting, "vector_method": VECTOR_METHOD,
            "raw_text_retained": False,
            "method": "merge_derived.py cross-source merge of per-source graphs",
            "sources": {s["name"]: {"documents": s["manifest"].get("documents"),
                                    "fields": sorted(s["fields"]), "min_df": s["manifest"].get("min_df")}
                        for s in sources},
            "skipped": sorted(x for s in sources for x in s["skipped"]),
            "limitations": LIMITATIONS,
        }
        (output / "graph-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        if global_output:
            nodes, edges, vectors = finalize(total, min_df)
            del total
            largest = max(largest, write_field(global_output, nodes, edges, vectors, max_bytes))
            excluded = [] if global_include_benchmark else [k for k in keys if k.startswith("benchmark--")]
            gm = {"documents": sum(f["documents"] for f in summaries if f"{f['sector']}--{f['field']}" in global_fields),
                  "nodes": len(nodes), "edges": len(edges), "nonempty_vectors": sum(bool(v) for v in vectors.values()),
                  "min_df": min_df, "weighting": weighting, "vector_method": VECTOR_METHOD,
                  "raw_text_retained": False,
                  "method": "merge_derived.py --global: one vector per term, every source field graph a contributor",
                  "contributing_fields": global_fields, "excluded_fields": excluded,
                  "benchmark_excluded": bool(excluded), "sources": sorted(manifest["sources"]),
                  "limitations": LIMITATIONS + GLOBAL_LIMITATIONS}
            (global_output / "graph-manifest.json").write_text(json.dumps(gm, indent=2) + "\n", encoding="utf-8")
            manifest["global"] = {k: gm[k] for k in ("nodes", "edges", "contributing_fields", "excluded_fields")}
        provenance = {"sources": {s["name"]: {"graph_manifest_sha256": s["sha256"]} for s in sources},
                      "min_df": min_df, "weighting": weighting}
        (output / "merged-sources.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    except BaseException:
        shutil.rmtree(output, ignore_errors=True)
        if global_output:
            shutil.rmtree(global_output, ignore_errors=True)
        raise
    manifest["largest_file_bytes"] = largest
    return manifest


VECTOR_LIMITATIONS = [
    "min_df is not applied here: a term absent from a source's vectors because that source's own min_df dropped it "
    "contributes nothing from that source.",
    "A page captured by two sources contributes twice.",
    "A summed vector blends source contexts once, at the end; source graphs are untouched and any vector can be "
    "recomputed from them.",
]
VECTOR_GLOBAL_LIMITATIONS = [
    "A term's single global vector blends its senses across fields; the per-field vectors remain the sense-specific ones.",
]


def read_vectors(path):
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                row = json.loads(line)
                yield row["term"], row.get("context") or {}


def unit(context):
    norm = math.sqrt(sum(v * v for v in context.values()))
    return {k: round(v / norm, 8) for k, v in sorted(context.items())} if norm else {}


def check_size(path, max_bytes):
    size = Path(path).stat().st_size
    if size > max_bytes:
        raise ValueError(f"{Path(path).parent.name}/{Path(path).name} is {size} bytes, over the {max_bytes} byte cap")
    return size


def sum_vectors(key, sources, weighting):
    """One field: returns ({term: summed context}, {term: audit entries}, documents, used source names)."""
    acc, audit, documents, used = {}, {}, 0, []
    for src in sources:
        directory = src["fields"].get(key)
        if directory is None:
            continue
        docs = src["docs"].get(key)
        if weighting == "documents" and not docs:
            raise ValueError(f"{src['name']}/{key}: no document count for documents weighting")
        weight = float(docs) if weighting == "documents" else 1.0
        used.append(src["name"])
        documents += docs or 0
        for term, context in read_vectors(directory / "vectors.jsonl"):
            total = acc.setdefault(term, {})
            for k, v in context.items():
                total[k] = total.get(k, 0.0) + weight * v
            norm = math.sqrt(sum(v * v for v in context.values()))
            audit.setdefault(term, []).append({"source": src["name"], "weight": weight,
                                               "norm_in_source": 1.0 if norm else 0, "context_size": len(context)})
    return acc, audit, documents, used


def merge_vectors(derived, output, includes=None, superseded=(), min_df=2, weighting="equal", max_mib=95,
                  global_output=None, global_include_benchmark=False):
    """Default --mode vectors: per-field summed unit vectors with audit trail, plus optional global vectors."""
    if weighting not in ("equal", "documents"):
        raise ValueError("weighting must be equal or documents")
    output = Path(output)
    if output.exists():
        raise ValueError(f"Output {output} already exists")
    global_output = Path(global_output) if global_output else None
    if global_output and (global_output.exists() or global_output.resolve() == output.resolve()):
        raise ValueError(f"Global output {global_output} already exists")
    names = select_sources(derived, includes, superseded)
    if not names:
        raise ValueError("No sources selected")
    sources = [load_source(derived, n, ("vectors.jsonl",)) for n in names]
    keys = sorted({k for s in sources for k in s["fields"]})
    if not keys:
        raise ValueError("No field vectors found in the selected sources")
    max_bytes = int(max_mib * 1024 * 1024)
    output.mkdir(parents=True)
    if global_output:
        global_output.mkdir(parents=True)
    summaries, largest = [], 0
    gacc, gaudit, gfields = {}, {}, []
    try:
        for key in keys:
            acc, audit, documents, used = sum_vectors(key, sources, weighting)
            directory = output / key
            directory.mkdir()
            vectors = {t: unit(acc[t]) for t in sorted(acc)}
            del acc
            with (directory / "vectors.jsonl").open("w", encoding="utf-8") as f:
                for term, ctx in vectors.items():
                    f.write(json.dumps({"term": term, "context": ctx}) + "\n")
            with (directory / "vector-sources.jsonl").open("w", encoding="utf-8") as f:
                for term in vectors:
                    f.write(json.dumps({"term": term, "sources": audit[term], "n_sources": len(audit[term])}) + "\n")
            for name in ("vectors.jsonl", "vector-sources.jsonl"):
                largest = max(largest, check_size(directory / name, max_bytes))
            sector, _, field = key.partition("--")
            summaries.append({"sector": sector, "field": field, "documents": documents, "terms": len(vectors),
                              "nonempty_vectors": sum(bool(v) for v in vectors.values()),
                              "terms_in_1_source": sum(len(a) == 1 for a in audit.values()),
                              "terms_in_2plus_sources": sum(len(a) > 1 for a in audit.values()), "sources": used})
            if global_output and (global_include_benchmark or not key.startswith("benchmark--")):
                gfields.append(key)
                weight = float(documents) if weighting == "documents" else 1.0
                if weighting == "documents" and not documents:
                    raise ValueError(f"{key}: no document count for documents weighting")
                for term, ctx in vectors.items():
                    total = gacc.setdefault(term, {})
                    for k, v in ctx.items():
                        total[k] = total.get(k, 0.0) + weight * v
                    gaudit.setdefault(term, []).append({"field": key, "weight": weight, "context_size": len(ctx)})
            del vectors, audit
        excluded = [k for k in keys if k.startswith("benchmark--") and k not in gfields]
        manifest = {
            "mode": "vectors", "weighting": weighting,
            "min_df": f"not applied; each source applied its own (requested {min_df} is ignored in vectors mode)",
            "sources": {s["name"]: {"documents": s["manifest"].get("documents"),
                                    "graph_manifest_sha256": s["sha256"], "min_df": s["manifest"].get("min_df")}
                        for s in sources},
            "fields": summaries, "contributing_fields": gfields if global_output else keys,
            "benchmark_excluded": bool(excluded) if global_output else False,
            "vector_method": "sum of per-source L2-normalized sparse context vectors, L2-renormalized",
            "raw_text_retained": False,
            "skipped": sorted(x for s in sources for x in s["skipped"]),
            "limitations": VECTOR_LIMITATIONS,
        }
        (output / "vector-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        if global_output:
            with (global_output / "vectors.jsonl").open("w", encoding="utf-8") as f, \
                    (global_output / "vector-sources.jsonl").open("w", encoding="utf-8") as g:
                for term in sorted(gacc):
                    f.write(json.dumps({"term": term, "context": unit(gacc[term])}) + "\n")
                    g.write(json.dumps({"term": term, "fields": gaudit[term], "n_fields": len(gaudit[term])}) + "\n")
            for name in ("vectors.jsonl", "vector-sources.jsonl"):
                largest = max(largest, check_size(global_output / name, max_bytes))
            gm = {"mode": "vectors", "weighting": weighting, "terms": len(gacc),
                  "nonempty_vectors": sum(bool(unit(v)) for v in gacc.values()),
                  "contributing_fields": gfields, "excluded_fields": excluded, "benchmark_excluded": bool(excluded),
                  "vector_method": "sum of per-field vectors (equal per field, or by field documents), L2-renormalized",
                  "raw_text_retained": False, "sources": manifest["sources"],
                  "limitations": VECTOR_LIMITATIONS + VECTOR_GLOBAL_LIMITATIONS}
            (global_output / "vector-manifest.json").write_text(json.dumps(gm, indent=2) + "\n", encoding="utf-8")
            manifest["global"] = {"terms": len(gacc), "contributing_fields": gfields, "excluded_fields": excluded}
        provenance = {"sources": {s["name"]: {"graph_manifest_sha256": s["sha256"]} for s in sources},
                      "mode": "vectors", "weighting": weighting}
        (output / "merged-sources.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    except BaseException:
        shutil.rmtree(output, ignore_errors=True)
        if global_output:
            shutil.rmtree(global_output, ignore_errors=True)
        raise
    manifest["largest_file_bytes"] = largest
    return manifest


def merge(*args, mode="vectors", **kwargs):
    if mode == "vectors":
        return merge_vectors(*args, **kwargs)
    if mode == "graph":
        return merge_graphs(*args, **kwargs)
    raise ValueError("mode must be vectors or graph")


def main():
    here = Path(__file__).resolve().parent
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--derived", type=Path, default=here / "derived")
    p.add_argument("--include", action="append", help="source directory name; repeatable. Default: all not superseded")
    p.add_argument("--superseded", type=Path, default=here / "derived-superseded.txt")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--mode", choices=["vectors", "graph"], default="vectors",
                   help="vectors (default): sum per-source vectors, graphs untouched; graph: legacy graph merge")
    p.add_argument("--min-df", type=int, default=2)
    p.add_argument("--weighting", choices=["equal", "documents"], default="equal")
    p.add_argument("--global", dest="global_output", type=Path, help="also write one all-fields graph here (new dir)")
    p.add_argument("--global-include-benchmark", action="store_true", help="keep benchmark--* fields in the global graph")
    p.add_argument("--max-mib", type=float, default=95)
    args = p.parse_args()
    superseded = read_superseded(args.superseded) if args.superseded.is_file() else []
    start = time.time()
    try:
        m = merge(args.derived, args.output, args.include, superseded, args.min_df, args.weighting, args.max_mib,
                  args.global_output, args.global_include_benchmark, mode=args.mode)
    except ValueError as exc:
        raise SystemExit(f"merge_derived: {exc}")
    g = m.get("global", {})
    if args.mode == "graph":
        counts = (f"{len(m['fields'])} field graphs, {sum(f['nodes'] for f in m['fields'])} nodes, "
                  f"{sum(f['edges'] for f in m['fields'])} edges" + (f", global {g['nodes']} nodes, {g['edges']} edges" if g else ""))
    else:
        counts = (f"{len(m['fields'])} field vector files, {sum(f['terms'] for f in m['fields'])} terms"
                  + (f", global {g['terms']} terms" if g else ""))
    print(f"merged {len(m['sources'])} sources ({args.mode} mode): {counts}, "
          f"largest file {m['largest_file_bytes']} bytes, {time.time() - start:.1f}s")


if __name__ == "__main__":
    main()
