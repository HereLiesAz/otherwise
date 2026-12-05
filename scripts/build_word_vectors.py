#!/usr/bin/env python3
"""Build data/swow/word-vectors.tsv and word-vectors.json: word vectors derived from the SWOW association graph.

Method: undirected co-association matrix from data/swow/edges.tsv (R123 strength, both directions summed), positive
pointwise mutual information with context smoothing (alpha 0.75), truncated SVD (128 dimensions), rows scaled by the
square root of the singular values, L2-normalized, then quantized to int8 on one global scale. Each output row is
``word<TAB>q1,q2,...`` with integers in [-127, 127]; cosine of two rows ranks word similarity. Readers need no scale.

Deterministic for a fixed numpy/scipy build: ARPACK starts from a fixed vector and component signs are fixed. Different
BLAS builds can move an integer by one unit, so --check compares with a tolerance of 1 instead of byte equality.
Build time only (needs numpy and scipy); the engines read the table and do not depend on either.

Run:   python3 -I scripts/build_word_vectors.py            # rewrite the table and its metadata
Check: python3 -I scripts/build_word_vectors.py --check    # rebuild in memory, compare to the shipped table
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import scipy
import scipy.sparse as sp
from scipy.sparse.linalg import svds

ROOT = Path(__file__).resolve().parent.parent
EDGES = ROOT / "data" / "swow" / "edges.tsv"
TABLE = ROOT / "data" / "swow" / "word-vectors.tsv"
META = ROOT / "data" / "swow" / "word-vectors.json"
DIMENSIONS = 128
ALPHA = 0.75   # context-distribution smoothing
POWER = 0.5    # exponent applied to the singular values
HEADER = ("# word<TAB>128 comma-separated integers in [-127,127]: PPMI+SVD vector derived from the SWOW association "
          "graph (data/swow/edges.tsv), L2-normalized before quantizing. Cosine ranks similarity. Derived data: see "
          "NOTICE.md and word-vectors.json. Rebuild with scripts/build_word_vectors.py.")


def build():
    rows = [l.rstrip("\n").split("\t") for l in EDGES.read_text(encoding="utf-8").splitlines()[1:] if l]
    words = sorted({r[0] for r in rows} | {r[1] for r in rows})
    index = {w: i for i, w in enumerate(words)}
    n = len(words)
    m = sp.coo_matrix(([float(r[2]) for r in rows], ([index[r[0]] for r in rows], [index[r[1]] for r in rows])), shape=(n, n)).tocsr()
    m = (m + m.T).tocoo()
    total = m.sum()
    row_sum = np.asarray(m.sum(axis=1)).ravel()
    ctx = np.asarray(m.sum(axis=0)).ravel() ** ALPHA
    ctx /= ctx.sum()
    pmi = np.log((m.data / total) / ((row_sum[m.row] / total) * ctx[m.col]))
    keep = pmi > 0
    ppmi = sp.csr_matrix((pmi[keep], (m.row[keep], m.col[keep])), shape=(n, n))
    u, s, _ = svds(ppmi, k=DIMENSIONS, v0=np.full(n, 1.0 / np.sqrt(n)))
    order = np.argsort(-s)
    u, s = u[:, order], s[order]
    u = u * np.where(u[np.abs(u).argmax(axis=0), np.arange(u.shape[1])] < 0, -1.0, 1.0)  # fix component signs
    x = u * s ** POWER
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    x = x / np.where(norms == 0, 1.0, norms)
    q = np.round(x / np.abs(x).max() * 127).astype(int)
    return words, q, len(rows)


def render(words, q):
    return HEADER + "\n" + "".join(f"{w}\t{','.join(map(str, v))}\n" for w, v in zip(words, q))


def main():
    words, q, edges = build()
    text = render(words, q)
    if "--check" in sys.argv:
        shipped = [l.split("\t") for l in TABLE.read_text(encoding="utf-8").splitlines()[1:]]
        assert [s[0] for s in shipped] == words, "vocabulary differs"
        worst = max(abs(int(a) - b) for s, v in zip(shipped, q) for a, b in zip(s[1].split(","), v))
        print(f"max integer difference {worst}")
        sys.exit(0 if worst <= 1 else 1)
    TABLE.write_text(text, encoding="utf-8", newline="\n")
    META.write_text(json.dumps({
        "source": "data/swow/edges.tsv (SWOW-EN18, CC BY-NC-ND 3.0; derived data, see NOTICE.md)",
        "edgesSha256": hashlib.sha256(EDGES.read_bytes()).hexdigest(),
        "edges": edges, "words": len(words), "dimensions": DIMENSIONS,
        "method": "PPMI (context smoothing 0.75) of the symmetrized R123 strengths, truncated SVD, rows scaled by singular values^0.5, L2-normalized, int8 on one global scale",
        "numpy": np.__version__, "scipy": scipy.__version__,
        "tableSha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }, indent=1) + "\n", encoding="utf-8")
    print(f"{len(words)} words x {DIMENSIONS} -> {TABLE} ({len(text) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
