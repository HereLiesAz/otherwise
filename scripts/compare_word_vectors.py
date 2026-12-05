#!/usr/bin/env python3
"""Compare the SWOW-derived word vectors with the MiniLM concept vectors and the existing association signals.

Concept level (always): for every PROBLEM_TENSION x DOMAIN_VEHICLE pair of the bundled library, compare
  gv    cosine distance of the SWOW word vectors of the two cue words (data/swow/word-vectors.tsv)
  mini  cosine distance of the bundled MiniLM concept vectors (data/vectors/vectors.tsv)
  cost  SWOW shortest-path cost between the cue words (the existing remoteness signal)
  rcos  1 - cosine of the two words' raw SWOW response vectors (the engine's response_cosine)
and report coverage, Spearman correlations and top-k overlaps.

Word level (with --benchmarks DIR): Spearman against human similarity ratings for gv, rcos and path cost. DIR holds
EN-SIMLEX-999.txt, EN-WS-353-ALL.txt and EN-MEN-TR-3k.txt (word<TAB>word<TAB>score or space separated; for example
github.com/mfaruqui/eval-word-vectors, data/word-sim). They are evaluation data only and are not part of this repository.
MiniLM cannot be scored at word level here: the bundled MiniLM vectors cover concept ids, not words.

Run: python3 -I scripts/compare_word_vectors.py [--benchmarks DIR]   (needs numpy and scipy; build time only)
"""
import statistics
import sys
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import scipy.sparse.csgraph as cg
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "python"))
from otherwise import DataDir  # noqa: E402

d = DataDir(ROOT / "data")


def table(name):
    out = {}
    for line in d.read(name).splitlines():
        if line and not line.startswith("#"):
            k, v = line.split("\t")
            out[k] = np.array([float(x) for x in v.split(",")])
    return out


def dist(a, b):
    return 1.0 - float(a @ b / np.linalg.norm(a) / np.linalg.norm(b))


def concept_level():
    rows, words, graph = d.library_rows(), d.swow_words(), d.association_graph()
    gv_t, mini = table("word_vectors"), table("vectors")
    role = {r.split("\t")[0]: r.split("\t")[1] for r in rows}
    tensions = [i for i, r in role.items() if r == "PROBLEM_TENSION"]
    vehicles = [i for i, r in role.items() if r == "DOMAIN_VEHICLE"]
    recs = []
    for t in tensions:
        costs = graph.costs_from(words[t]) if t in words else {}
        for v in vehicles:
            wt, wv = words.get(t), words.get(v)
            rc = graph.response_cosine(wt, wv) if wt and wv else None
            recs.append({
                "t": t, "v": v,
                "mini": dist(mini[t], mini[v]) if t in mini and v in mini else None,
                "gv": dist(gv_t[wt], gv_t[wv]) if wt in gv_t and wv in gv_t else None,
                "cost": costs.get(wv),
                "rcos": None if rc is None else 1.0 - rc,
            })
    print(f"## Concept level: {len(tensions)} tensions x {len(vehicles)} vehicles = {len(recs)} pairs\n")
    print("Coverage (pairs with a value): " + ", ".join(f"{k} {sum(r[k] is not None for r in recs)}" for k in ("gv", "mini", "cost", "rcos")) + "\n")
    print("Spearman (rows: pairs where both exist)\n\n| a | b | rho | pairs |\n|---|---|---|---|")
    for a, b in [("gv", "mini"), ("gv", "cost"), ("gv", "rcos"), ("mini", "cost"), ("mini", "rcos"), ("cost", "rcos")]:
        p = [(r[a], r[b]) for r in recs if r[a] is not None and r[b] is not None]
        print(f"| {a} | {b} | {spearmanr(*zip(*p))[0]:.3f} | {len(p)} |")
    full = [r for r in recs if all(r[k] is not None for k in ("gv", "mini", "cost"))]
    print(f"\nTop-k most remote pairs shared (of {len(full)} pairs with all three)\n\n| a | b | top 100 | top 500 | mean of each tension's top 5 |\n|---|---|---|---|---|")
    for a, b in [("gv", "mini"), ("gv", "cost"), ("mini", "cost")]:
        def top(k, n):
            return {(r["t"], r["v"]) for r in sorted(full, key=lambda r: (-r[k], r["t"], r["v"]))[:n]}
        ov = []
        for t in tensions:
            rr = [r for r in full if r["t"] == t]
            ov.append(len({r["v"] for r in sorted(rr, key=lambda r: (-r[a], r["v"]))[:5]} & {r["v"] for r in sorted(rr, key=lambda r: (-r[b], r["v"]))[:5]}))
        print(f"| {a} | {b} | {len(top(a, 100) & top(b, 100))} | {len(top(a, 500) & top(b, 500))} | {statistics.mean(ov):.2f} / 5 |")
    for t in tensions[:2]:
        print(f"\nMost distant five vehicles for `{t}`:\n")
        for k in ("mini", "gv", "cost"):
            print(f"- {k}: " + ", ".join(r["v"] for r in sorted([r for r in full if r["t"] == t], key=lambda r: (-r[k], r["v"]))[:5]))


def word_level(bench_dir):
    rows = [l.split("\t") for l in d.read("edges").splitlines()[1:] if l]
    vocab = sorted({r[0] for r in rows} | {r[1] for r in rows})
    ix = {w: i for i, w in enumerate(vocab)}
    gv = table("word_vectors")
    best = {}
    for r in rows:
        a, b, w = ix[r[0]], ix[r[1]], float(r[2])
        for k in ((a, b), (b, a)):
            best[k] = max(best.get(k, 0.0), w)
    i, j = zip(*best)
    cost = sp.csr_matrix((np.array([-np.log(best[k]) for k in best]) + 1e-9, (i, j)), shape=(len(vocab),) * 2)
    resp = {}
    for r in rows:
        resp.setdefault(r[0], {})[r[1]] = float(r[2])

    def rcos(a, b):
        va, vb = resp.get(a), resp.get(b)
        if not va or not vb:
            return None
        return sum(x * vb.get(k, 0.0) for k, x in va.items()) / np.sqrt(sum(x * x for x in va.values()) * sum(x * x for x in vb.values()))
    print("\n## Word level: Spearman against human similarity ratings\n\n| set | pairs in vocabulary | word vectors | response cosine | path cost |\n|---|---|---|---|---|")
    for name, file in (("SimLex-999", "EN-SIMLEX-999.txt"), ("WordSim-353", "EN-WS-353-ALL.txt"), ("MEN", "EN-MEN-TR-3k.txt")):
        pairs = [(a.lower(), b.lower(), float(s)) for a, b, s in (l.split() for l in (Path(bench_dir) / file).read_text().splitlines() if l.strip())]
        pairs = [p for p in pairs if p[0] in ix and p[1] in ix]
        srcs = sorted({ix[a] for a, _, _ in pairs})
        dm = cg.dijkstra(cost, indices=srcs)
        pos = {s: k for k, s in enumerate(srcs)}
        g = ([], []); r_ = ([], []); c = ([], [])
        for a, b, s in pairs:
            if a in gv and b in gv:
                g[0].append(-dist(gv[a], gv[b])); g[1].append(s)
            x = rcos(a, b)
            if x is not None:
                r_[0].append(x); r_[1].append(s)
            y = dm[pos[ix[a]], ix[b]]
            if np.isfinite(y):
                c[0].append(-y); c[1].append(s)
        f = lambda t: f"{spearmanr(*t)[0]:.3f} ({len(t[0])})"
        print(f"| {name} | {len(pairs)} | {f(g)} | {f(r_)} | {f(c)} |")


if __name__ == "__main__":
    concept_level()
    if "--benchmarks" in sys.argv:
        word_level(sys.argv[sys.argv.index("--benchmarks") + 1])
