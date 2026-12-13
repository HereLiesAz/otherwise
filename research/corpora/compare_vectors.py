#!/usr/bin/env python3
"""Compare two vector sets term by term and write a JSON + markdown report.

A and B are each a directory laid out as <root>/<sector--field>/vectors.jsonl (a merge_derived.py output, or a
derived/<run> directory), or a directory holding vectors.jsonl directly (a --global output, compared as the single
field "(global)"). Per field and overall (cosine and overlap use only terms that have a non-empty vector on both sides; empty ones are counted separately): term counts in A, B and both, Jaccard of the term sets, the cosine
similarity distribution over shared terms (mean, median, p10, p90, share below 0.5), mean overlap of the top-k
context neighbours, and terms only in A or only in B (counts and 20 examples). With `--sources DERIVED_DIR`, each
vector in A is also compared with the same term's vector in every source run containing the field (min and mean
cosine), as a sanity check that a merged vector stays close to its sources. Only vectors are read; no text exists
here. Output is deterministic.
"""
import argparse
import json
import math
import sys
from pathlib import Path

GLOBAL = "(global)"


def load(path):
    vectors = {}
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                row = json.loads(line)
                vectors[row["term"]] = row.get("context") or {}
    return vectors


def layout(root):
    """Map field name to its vectors.jsonl path."""
    root = Path(root)
    if (root / "vectors.jsonl").is_file():
        return {GLOBAL: root / "vectors.jsonl"}
    return {p.name: p / "vectors.jsonl" for p in sorted(root.iterdir()) if (p / "vectors.jsonl").is_file()}


def cosine(a, b):
    if len(a) > len(b):
        a, b = b, a
    dot = sum(v * b.get(k, 0.0) for k, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def top(context, k):
    return [t for t, _ in sorted(context.items(), key=lambda kv: (-kv[1], kv[0]))[:k]]


def percentile(sorted_values, q):
    if not sorted_values:
        return None
    return sorted_values[min(len(sorted_values) - 1, int(q * len(sorted_values)))]


def distribution(values):
    values = sorted(values)
    if not values:
        return {"n": 0}
    return {"n": len(values), "mean": round(sum(values) / len(values), 6), "median": round(percentile(values, 0.5), 6),
            "p10": round(percentile(values, 0.1), 6), "p90": round(percentile(values, 0.9), 6),
            "share_below_0.5": round(sum(v < 0.5 for v in values) / len(values), 6)}


def source_runs(derived, field, wanted):
    for run in sorted(Path(derived).iterdir()):
        if wanted is not None and run.name not in wanted:
            continue
        path = run / field / "vectors.jsonl"
        if path.is_file():
            yield run.name, path


def compare_field(field, path_a, path_b, k, examples, sources=None, wanted=None):
    a, b = load(path_a) if path_a else {}, load(path_b) if path_b else {}
    both = sorted(set(a) & set(b))
    only_a, only_b = sorted(set(a) - set(b)), sorted(set(b) - set(a))
    cosines, overlaps, scored = [], [], []
    empty = {"both": 0, "only_a": 0, "only_b": 0}
    for t in both:
        if not a[t] or not b[t]:
            empty["both" if not a[t] and not b[t] else "only_a" if not a[t] else "only_b"] += 1
            continue
        c = cosine(a[t], b[t])
        cosines.append(c)
        scored.append((c, t))
        if a[t] and b[t]:
            n = min(k, len(a[t]), len(b[t]))
            overlaps.append(len(set(top(a[t], k)) & set(top(b[t], k))) / n)
    scored.sort()
    out = {"field": field, "terms_a": len(a), "terms_b": len(b), "terms_both": len(both),
           "jaccard": round(len(both) / len(set(a) | set(b)), 6) if (a or b) else None,
           "empty_vector_in_shared_terms": {"in_a_only": empty["only_a"], "in_b_only": empty["only_b"], "in_both": empty["both"]},
           "cosine": distribution(cosines),
           "top_k": k, "top_k_overlap_mean": round(sum(overlaps) / len(overlaps), 6) if overlaps else None,
           "only_a": {"count": len(only_a), "examples": only_a[:20]},
           "only_b": {"count": len(only_b), "examples": only_b[:20]},
           "most_different": [{"term": t, "cosine": round(c, 6), "top_a": top(a[t], 5), "top_b": top(b[t], 5)}
                              for c, t in scored[:examples]]}
    if sources and a:
        mins, means, n_sources = [], [], {}
        for name, path in source_runs(sources, field, wanted):
            n_sources[name] = 0
            sv = load(path)
            for t, ctx in sv.items():
                if t in a and ctx:
                    n_sources[name] += 1
                    n_sources.setdefault(("sims", t), []).append(cosine(a[t], ctx))
        sims = [v for key, v in n_sources.items() if isinstance(key, tuple)]
        for v in sims:
            mins.append(min(v))
            means.append(sum(v) / len(v))
        out["to_sources"] = {"terms_checked": len(sims), "per_source_terms": {n: c for n, c in n_sources.items() if isinstance(n, str)},
                             "min_cosine": distribution(mins), "mean_cosine": distribution(means)}
    return out


def compare(a_root, b_root, k=10, examples=5, sources=None):
    la, lb = layout(a_root), layout(b_root)
    wanted = None
    merged = Path(a_root) / "merged-sources.json"
    if sources and merged.is_file():
        wanted = set(json.loads(merged.read_text())["sources"])
    fields = []
    pooled = {"cosines": [], "overlaps": 0}
    for field in sorted(set(la) | set(lb)):
        fields.append(compare_field(field, la.get(field), lb.get(field), k, examples, sources, wanted))
    total_a, total_b = sum(f["terms_a"] for f in fields), sum(f["terms_b"] for f in fields)
    both = sum(f["terms_both"] for f in fields)
    weighted = lambda key: (sum(f[key] * f["terms_both"] for f in fields if f[key] is not None and f["terms_both"]) / both
                            if both else None)
    mean_cos = sum(f["cosine"]["mean"] * f["terms_both"] for f in fields if f["cosine"].get("n")) / both if both else None
    return {"a": str(a_root), "b": str(b_root), "overall": {
                "fields": len(fields), "terms_a": total_a, "terms_b": total_b, "terms_both": both,
                "jaccard": round(both / (total_a + total_b - both), 6) if total_a + total_b - both else None,
                "cosine_mean_weighted_by_shared_terms": round(mean_cos, 6) if mean_cos is not None else None,
                "top_k_overlap_mean_weighted": round(weighted("top_k_overlap_mean"), 6) if weighted("top_k_overlap_mean") is not None else None},
            "fields": fields}


def markdown(report):
    o = report["overall"]
    lines = ["# Vector comparison", "", f"A: `{report['a']}`", f"B: `{report['b']}`", "",
             f"Overall: {o['fields']} fields, terms A {o['terms_a']}, B {o['terms_b']}, both {o['terms_both']}, "
             f"Jaccard {o['jaccard']}, mean cosine {o['cosine_mean_weighted_by_shared_terms']}, "
             f"top-k overlap {o['top_k_overlap_mean_weighted']}", "",
             "| field | A | B | both | Jaccard | cos mean | cos median | cos p10 | below 0.5 | top-k overlap |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for f in report["fields"]:
        c = f["cosine"]
        lines.append(f"| {f['field']} | {f['terms_a']} | {f['terms_b']} | {f['terms_both']} | {f['jaccard']} | "
                     f"{c.get('mean')} | {c.get('median')} | {c.get('p10')} | {c.get('share_below_0.5')} | "
                     f"{f['top_k_overlap_mean']} |")
    src = [f for f in report["fields"] if "to_sources" in f]
    if src:
        lines += ["", "## A versus its source vectors", "", "| field | terms | min-cos mean | min-cos p10 | mean-cos mean |", "|---|---|---|---|---|"]
        for f in src:
            s = f["to_sources"]
            lines.append(f"| {f['field']} | {s['terms_checked']} | {s['min_cosine'].get('mean')} | "
                         f"{s['min_cosine'].get('p10')} | {s['mean_cosine'].get('mean')} |")
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("a", type=Path)
    p.add_argument("b", type=Path)
    p.add_argument("--output", type=Path, required=True, help="new directory for report.json and report.md")
    p.add_argument("--top-k", type=int, default=10)
    p.add_argument("--examples", type=int, default=5)
    p.add_argument("--sources", type=Path, help="derived/ directory, to compare A's vectors with its source vectors")
    args = p.parse_args()
    if args.output.exists():
        raise SystemExit(f"compare_vectors: {args.output} already exists")
    if args.top_k < 1:
        raise SystemExit("compare_vectors: --top-k must be positive")
    report = compare(args.a, args.b, args.top_k, args.examples, args.sources)
    args.output.mkdir(parents=True)
    (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (args.output / "report.md").write_text(markdown(report), encoding="utf-8")
    o = report["overall"]
    print(f"{o['fields']} fields, terms both {o['terms_both']}, Jaccard {o['jaccard']}, "
          f"mean cosine {o['cosine_mean_weighted_by_shared_terms']}", file=sys.stdout)


if __name__ == "__main__":
    main()
