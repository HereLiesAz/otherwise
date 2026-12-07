#!/usr/bin/env python3
"""Build independent corpus evidence graphs and sparse distributional vectors.

Consume text once, persist only statistics and document provenance. Edges count
document-level local context, not causal or explicitly asserted relationships.
Vectors are sparse positive-PMI context profiles, not neural embeddings.
"""
import argparse
import csv
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path


def document_features(text, stop, window=8):
    """Return unique nodes and edges per document; never cross line boundaries."""
    nodes, edges = set(), set()
    for line in text.lower().splitlines():
        words = re.findall(r"[a-z0-9]+", line)
        spans = []
        for start in range(len(words)):
            for length in range(1, min(3, len(words) - start) + 1):
                phrase = words[start:start + length]
                if any(len(w) < 3 or w in stop or w.isdigit() for w in phrase):
                    break
                term = " ".join(phrase)
                nodes.add(term)
                spans.append((start, start + length, term))
        for i, (start, end, left) in enumerate(spans):
            for j in range(i + 1, len(spans)):  # index, not a slice: no copy of the remaining spans per window
                other, finish, right = spans[j]
                if other >= end + window:
                    break
                if other >= end and left != right:
                    edges.add(tuple(sorted((left, right))))
    return nodes, edges


def write_graph(documents, output, stop, min_df=2, window=8):
    """Write per-field graphs and vectors; normalize sites/subfields equally.

    Source text never enters output. Retain per-document feature counts and
    provenance, not reconstructible token sequences. All observed document
    frequencies are counted once per document. Independent field spaces must
    not be compared by coordinate index.
    """
    if min_df < 1 or window < 1:
        raise ValueError("min_df and window must be positive")
    output = Path(output)
    sizes = Counter()
    node_counts = defaultdict(Counter)
    edge_counts = defaultdict(Counter)
    seen = set()
    count = 0
    with (output / "provenance.jsonl").open("w", encoding="utf-8") as provenance:
        for doc in documents:
            text = doc["text"]
            digest = hashlib.sha256(" ".join(text.split()).encode()).hexdigest()
            if digest in seen:
                continue
            seen.add(digest)
            field = (doc["sector"], doc["field"])
            group = (doc["subfield"], doc["source"])
            key = (field, group)
            nodes, edges = document_features(text, stop, window)
            sizes[key] += 1
            node_counts[key].update(nodes)
            edge_counts[key].update(edges)
            meta = {k: v for k, v in doc.items() if k != "text"}
            meta.update(content_sha256=digest, nodes=len(nodes), edges=len(edges))
            provenance.write(json.dumps(meta, ensure_ascii=False) + "\n")
            count += 1
    by_field = defaultdict(lambda: defaultdict(list))
    for field, group in sizes:
        by_field[field][group[0]].append(group)
    summaries = []
    for field, subs in sorted(by_field.items()):
        groups = [g for gs in subs.values() for g in gs]
        weights = {g: 1 / (len(subs) * len(subs[g[0]]) * sizes[field, g]) for g in groups}
        nd, ed = Counter(), Counter()
        nr, er = Counter(), Counter()
        for g in groups:
            for term, n in node_counts[field, g].items():
                nd[term] += n
                nr[term] += n * weights[g]
            for edge, n in edge_counts[field, g].items():
                ed[edge] += n
                er[edge] += n * weights[g]
        vocab = {term for term, n in nd.items() if n >= min_df}
        kept = {edge: n for edge, n in ed.items() if n >= min_df and all(t in vocab for t in edge)}
        # Distributional vectors use weighted graph adjacency as context mass.
        marginal = Counter()
        for (a, b), _ in kept.items():
            marginal[a] += er[a, b]
            marginal[b] += er[a, b]
        total = sum(marginal.values())
        vectors = defaultdict(dict)
        for a, b in kept:
            pmi = math.log(er[a, b] * total / (marginal[a] * marginal[b]))
            if pmi > 0:
                vectors[a][b] = pmi
                vectors[b][a] = pmi
        directory = output / ("--".join(field))
        if directory.resolve().parent != output.resolve():
            raise ValueError("Invalid field label")
        directory.mkdir(exist_ok=False)
        with (directory / "nodes.tsv").open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t")
            w.writerow(["term", "document_frequency", "balanced_rate"])
            w.writerows((t, nd[t], f"{nr[t]:.8f}") for t in sorted(vocab))
        with (directory / "edges.tsv").open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t")
            w.writerow(["left", "right", "document_frequency", "balanced_rate", "context_ppmi"])
            w.writerows((a, b, kept[a, b], f"{er[a,b]:.8f}", f"{vectors[a].get(b,0):.8f}") for a,b in sorted(kept))
        with (directory / "vectors.jsonl").open("w", encoding="utf-8") as f:
            for term in sorted(vocab):
                vector = vectors.get(term, {})
                norm = math.sqrt(sum(v*v for v in vector.values()))
                f.write(json.dumps({"term":term,"context":{k:round(v/norm,8) for k,v in sorted(vector.items())} if norm else {}})+"\n")
        summaries.append({"sector":field[0],"field":field[1],"documents":sum(sizes[field,g] for g in groups),
                          "nodes":len(vocab),"edges":len(kept),"nonempty_vectors":sum(bool(v) for v in vectors.values())})
    summary = {"documents":count,"fields":summaries,"min_df":min_df,"window":window,
               "vector_method":"L2-normalized sparse positive-PMI weighted context adjacency",
               "raw_text_retained":False}
    (output / "graph-manifest.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    return summary


def json_documents(paths):
    """Read previously acquired document records without copying their text."""
    for path in paths:
        with path.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    yield json.loads(line)


def title_documents(paths, hierarchy):
    """Adapt existing three-column bibliographic and catalog title collections."""
    mapping = {}
    for path in hierarchy:
        with path.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f, delimiter="\t"):
                if row["domain_id"] in mapping:
                    raise ValueError("Duplicate domain ID")
                mapping[row["domain_id"]] = row
    for path in paths:
        with path.open(encoding="utf-8", newline="") as f:
            for id_, domain, title in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):  # titles hold literal quotation marks
                r = mapping[domain]
                yield {"id":id_,"sector":r["sector"],"field":r["field"],"subfield":r["subfield"],
                       "source":path.name,"domain":domain,"record_kind":r["record_kind"],"text":title}


def main():
    from archive_collect import STOP
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("inputs", nargs="+", type=Path)
    p.add_argument("--hierarchy", action="append", type=Path, default=[])
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--min-df", type=int, default=2)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    docs = title_documents(args.inputs,args.hierarchy) if args.hierarchy else json_documents(args.inputs)
    result = write_graph(docs,args.output,STOP,args.min_df)
    if not result["documents"]:
        raise SystemExit("No documents processed")


if __name__ == "__main__":
    main()
