"""Secondary research evidence: observed term graphs and sparse context vectors.

Reads the per-field outputs of ``research/corpora/corpus_graph.py`` (``nodes.tsv``,
``vectors.jsonl`` and ``graph-manifest.json``). It never alters primary ranks and asserts no
mechanism: results are document-level co-occurrence evidence, grouped by field, each field
capped at the same quota whatever its size. Every source keeps its own context space, so
vectors from different sources are compared only within their own space, never across.

The research corpora carry noncommercial and attribution terms and are not bundled with the
engine; callers must supply the directory explicitly.
"""
from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple, Union

from ._fmt import u16

# A benchmark topic is not a scientific field and archival catalogue records are not creative
# work; the research index excludes both, so retrieval does too unless a caller overrides it.
EXCLUDED_FIELDS = frozenset({"benchmark--crossbee", "creative--archives_and_libraries"})


def read_superseded(path: Union[str, Path]) -> List[str]:
    """Names listed in a ``derived-superseded.txt`` (one directory name per line, ``#`` comments)."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [l.strip() for l in lines if l.strip() and not l.lstrip().startswith("#")]


def normalize(term: str) -> str:
    """Normalize as the corpus builder does: lowercase alphanumeric words joined by one space."""
    return " ".join(re.findall(r"[a-z0-9]+", term.lower()))


class _Space:
    """One field of one collection: an independent graph and context space."""

    def __init__(self, collection: str, field: str, record_kind: str, directory: Path):
        self.collection, self.field, self.record_kind, self.directory = collection, field, record_kind, directory
        self.nodes: Dict[str, Tuple[int, float]] = {}
        with (directory / "nodes.tsv").open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f, delimiter="\t"):
                self.nodes[row["term"]] = (int(row["document_frequency"]), float(row["balanced_rate"]))
        self._vectors: Optional[Dict[str, Dict[str, float]]] = None
        self._norms: Dict[str, float] = {}

    @property
    def vectors(self) -> Dict[str, Dict[str, float]]:
        if self._vectors is None:
            self._vectors = {}
            with (self.directory / "vectors.jsonl").open(encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        row = json.loads(line)
                        self._vectors[row["term"]] = row["context"]
        return self._vectors

    def norm(self, term: str) -> float:
        value = self._norms.get(term)
        if value is None:
            value = self._norms[term] = _norm(self.vectors.get(term, {}))
        return value

    def label(self) -> dict:
        return {"collection": self.collection, "record_kind": self.record_kind}


def _round6(x: float) -> float:
    """Six decimals, computed the same way in Python, JS and Kotlin (the languages' own rounders differ at ties)."""
    return math.floor(x * 1e6 + 0.5) / 1e6


def _top(items: Iterable[Tuple[str, float]], limit: int) -> List[dict]:
    ranked = sorted(items, key=lambda kv: (-kv[1], u16(kv[0])))[:limit]
    return [{"term": t, "weight": _round6(w)} for t, w in ranked]


def _norm(a: Dict[str, float]) -> float:
    return math.sqrt(sum(w * w for w in a.values()))


def _cosine(a: Dict[str, float], b: Dict[str, float], norms: float) -> float:
    """``norms`` is the product of the two vector lengths, precomputed by the caller."""
    if len(a) > len(b):
        a, b = b, a
    dot = sum(w * b.get(t, 0.0) for t, w in a.items())
    return dot / norms if norms else 0.0


class SecondaryGraph:
    """Lookup over every materialized graph below ``root`` (any depth).

    Collections named in ``superseded`` are skipped: a newer run replaced them, and loading both would count the same
    sources twice. Left as ``None``, the list is read from ``derived-superseded.txt`` beside a directory named
    ``derived`` (the repository layout); pass ``()`` to load every collection.
    """

    def __init__(self, root: Union[str, Path], exclude: Iterable[str] = EXCLUDED_FIELDS,
                 superseded: Optional[Iterable[str]] = None):
        self.root = Path(root)
        if not self.root.is_dir():
            raise FileNotFoundError(f"secondary evidence directory not found: {self.root}")
        excluded = set(exclude)
        if superseded is None:
            listing = self.root.parent / "derived-superseded.txt"
            superseded = read_superseded(listing) if self.root.name == "derived" and listing.is_file() else ()
        retired = set(superseded)
        self.spaces: List[_Space] = []
        for nodes in sorted(self.root.glob("**/nodes.tsv")):
            directory = nodes.parent
            if directory.name in excluded or directory.parent.name in retired or not (directory / "vectors.jsonl").is_file():
                continue
            manifest = directory.parent / "graph-manifest.json"
            kind = json.loads(manifest.read_text(encoding="utf-8")).get("record_kind", "unknown") if manifest.is_file() else "unknown"
            self.spaces.append(_Space(directory.parent.name, directory.name, kind, directory))
        if not self.spaces:
            raise FileNotFoundError(f"no materialized graphs under {self.root}")
        self._memo: Dict[Tuple[str, int], Dict[str, List[dict]]] = {}

    def fields(self) -> List[str]:
        return sorted({s.field for s in self.spaces})

    def evidence(self, term: str, limit: int = 5) -> Dict[str, List[dict]]:
        """Observed frequency, strongest context terms and most similar terms, per field."""
        if limit < 0:
            raise ValueError("limit must be nonnegative")
        wanted = normalize(term)
        if (wanted, limit) in self._memo:  # a term recurs across many ranked pairs
            return self._memo[wanted, limit]
        found: Dict[str, List[dict]] = {}
        for space in self.spaces:
            if wanted not in space.nodes:
                continue
            frequency, rate = space.nodes[wanted]
            vector = space.vectors.get(wanted, {})
            keys = vector.keys()
            # A vector sharing no context term has cosine 0 and is never listed, so skip it outright.
            similar = ((t, _cosine(vector, v, space.norm(wanted) * space.norm(t))) for t, v in space.vectors.items()
                       if t != wanted and not keys.isdisjoint(v))
            found.setdefault(space.field, []).append({
                **space.label(), "term": wanted, "document_frequency": frequency, "balanced_rate": rate,
                "context": _top(vector.items(), limit),
                "similar": _top(((t, c) for t, c in similar if c > 0), limit)})
        self._memo[wanted, limit] = dict(sorted(found.items()))
        return self._memo[wanted, limit]

    def bridge(self, first: str, second: str, limit: int = 5) -> Dict[str, List[dict]]:
        """Context shared by two terms inside the same space; spaces lacking either term are skipped."""
        if limit < 0:
            raise ValueError("limit must be nonnegative")
        a, b = normalize(first), normalize(second)
        found: Dict[str, List[dict]] = {}
        for space in self.spaces:
            if a not in space.nodes or b not in space.nodes or a == b:
                continue
            va, vb = space.vectors.get(a, {}), space.vectors.get(b, {})
            shared = [(t, min(va[t], vb[t])) for t in va.keys() & vb.keys()]
            found.setdefault(space.field, []).append({
                **space.label(), "first": a, "second": b, "cosine": _round6(_cosine(va, vb, space.norm(a) * space.norm(b))),
                "direct_context": _round6(max(va.get(b, 0.0), vb.get(a, 0.0))),
                "shared_context": _top(shared, limit)})
        return dict(sorted(found.items()))


def terms_for(identifier: str, words: Optional[Dict[str, str]] = None) -> List[str]:
    """Candidate lookup terms for a concept id: its SWOW word if known, then its spelled-out id."""
    candidates = []
    if words and identifier in words:
        candidates.append(normalize(words[identifier]))
    candidates.append(normalize(identifier.replace("_", " ")))
    return [c for i, c in enumerate(candidates) if c and c not in candidates[:i]]
