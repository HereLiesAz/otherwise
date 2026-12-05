"""Word vectors derived from the SWOW association graph (port of WordVectors.kt).

``data/swow/word-vectors.tsv`` holds ``word<TAB>int,int,...``. Cosine ranks lay similarity of two words from how
people associate to them. It complements the encoder embeddings and never replaces them; like them it is evidence,
never proof of a valid analogy. Words outside the table are unknown, never zero.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from ._fmt import is_blank, kotlin_lines
from .bisociative import cosine_distance


class WordVectors:
    """Parsed word-vector table."""

    def __init__(self, vectors: Dict[str, List[float]]):
        self._vectors = vectors

    @property
    def size(self) -> int:
        """Number of words."""
        return len(self._vectors)

    @property
    def dimension(self) -> int:
        """Vector length."""
        return len(next(iter(self._vectors.values())))

    def __contains__(self, word: str) -> bool:
        return word.lower() in self._vectors

    def vector(self, word: str) -> Optional[List[float]]:
        """Vector of ``word``, or None when it is not in the table."""
        return self._vectors.get(word.lower())

    def cosine(self, a: str, b: str) -> Optional[float]:
        """Cosine similarity of two words, or None when either is unknown."""
        d = cosine_distance(self.vector(a), self.vector(b))
        return None if d is None else 1.0 - d

    @classmethod
    def parse(cls, tsv: str) -> "WordVectors":
        """Parse ``word<TAB>v1,v2,...`` rows; ``#`` lines and blanks are skipped. Values are integers, vectors non-zero, one dimension."""
        out: Dict[str, List[float]] = {}
        dimension = -1
        for line in kotlin_lines(tsv):
            if not line or line.startswith("#"):
                continue
            f = line.split("\t")
            if len(f) != 2:
                raise ValueError(f"word vector row needs 2 fields: {line[:40]}")
            values = [float(int(x)) for x in f[1].split(",")]
            if not any(v != 0.0 for v in values):
                raise ValueError(f"vector for {f[0]} must be non-zero")
            if dimension < 0:
                dimension = len(values)
            if len(values) != dimension:
                raise ValueError(f"vector for {f[0]} has dimension {len(values)}, expected {dimension}")
            out.setdefault(f[0], values)
        if not out:
            raise ValueError("No word vectors found")
        return cls(out)


def word_vector_rows(vectors: WordVectors, words: str, rows: List[str]) -> List[str]:
    """``id<TAB>v1,v2,...`` for every non-bridge concept whose cue word is in ``vectors`` (the ``word_vectors`` input of the ranker).

    ``words`` is ``id<TAB>word`` text and ``rows`` are concept rows. Concepts without a cue word or a vector are omitted.
    """
    cue: Dict[str, str] = {}
    for line in kotlin_lines(words):
        if is_blank(line) or line.startswith("#"):
            continue
        f = line.split("\t")
        if len(f) >= 2:
            cue[f[0]] = f[1].lower()
    out: List[str] = []
    for row in rows:
        f = row.split("\t")
        if f[1] == "MECHANISM_BRIDGE":
            continue
        v = vectors.vector(cue[f[0]]) if f[0] in cue else None
        if v is not None:
            out.append(f[0] + "\t" + ",".join(str(int(x)) for x in v))
    return out
