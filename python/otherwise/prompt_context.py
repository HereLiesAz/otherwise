"""Reference text a synthesis prompt can carry beyond mechanism names (port of PromptContext.kt)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cached_property  # Python >= 3.8
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

from ._fmt import is_blank, kotlin_double, kotlin_lines

if TYPE_CHECKING:  # pragma: no cover
    from .synthesis import SynthesisMode


@dataclass(frozen=True)
class LexiconEntry:
    """Words for one mechanism: WordNet terms and VerbNet verbs."""

    terms: List[str]
    verbs: List[str]


@dataclass(frozen=True)
class _Idiom:
    text: str
    meaning: str
    cosines: Dict[str, float]


def _tsv_lines(text: str) -> List[List[str]]:
    return [l.split("\t") for l in kotlin_lines(text) if not is_blank(l) and not l.startswith("#")]


def _to_float(text: str) -> Optional[float]:
    try:
        return float(text)
    except ValueError:
        return None


class PromptContext:
    """Definitions, lexicon, norms and idioms as raw TSV text, parsed lazily.

    definitions: ``id<TAB>text``; lexicon: the otherwise lexicon.tsv; norms: ``word<TAB>zipf``;
    idioms: ``idiom<TAB>meaning<TAB>bridge:cosine|bridge:cosine|...``.
    """

    def __init__(self, definitions: str = "", lexicon: str = "", norms: str = "", idioms: str = "",
                 idiom_min_cosine: float = 0.4):
        self._definitions, self._lexicon, self._norms, self._idioms = definitions, lexicon, norms, idioms
        self.idiom_min_cosine = idiom_min_cosine

    @cached_property
    def _meanings(self) -> Dict[str, str]:
        return {f[0]: f[1] for f in _tsv_lines(self._definitions) if len(f) >= 2}

    @cached_property
    def _words(self) -> Dict[str, LexiconEntry]:
        return {f[0]: LexiconEntry([x for x in f[2].split("|") if x], [x for x in f[4].split("|") if x])
                for f in _tsv_lines(self._lexicon) if len(f) >= 5}

    @cached_property
    def _frequency(self) -> Dict[str, float]:
        out: Dict[str, float] = {}
        for f in _tsv_lines(self._norms):
            v = _to_float(f[1]) if len(f) > 1 else None
            if v is not None:
                out[f[0].lower()] = v
        return out

    @cached_property
    def _idiom_rows(self) -> List[_Idiom]:
        rows = []
        for f in _tsv_lines(self._idioms):
            if len(f) < 3:
                continue
            cosines: Dict[str, float] = {}
            for x in f[2].split("|"):
                i = x.rfind(":")
                if i <= 0:
                    continue
                v = _to_float(x[i + 1:])
                if v is not None:
                    cosines[x[:i]] = v
            rows.append(_Idiom(f[0], f[1].split(";", 1)[0], cosines))
        return rows

    def _familiar(self, items: List[str]) -> List[str]:
        """Most familiar words first (norms); words without a norm last in their original order."""
        if not self._frequency:
            return items
        return sorted(items, key=lambda w: self._frequency.get(w.lower(), -math.inf), reverse=True)

    def blocks(self, bridges: List[str], mode: "SynthesisMode", max_bridges: int = 4) -> str:
        """Reference blocks for ``bridges``, or "" when there is nothing to add.

        IMAGE_PREMISE gets mechanism meanings only: its instruction forbids requiring either domain's
        vocabulary, so no word lists or idioms are offered. At most ``max_bridges`` mechanisms are described.
        """
        chosen = [b for b in bridges if b][:max_bridges]
        out: List[str] = []
        described = [f"- {b}: {self._meanings[b]}" for b in chosen if b in self._meanings]
        if described:
            out.append("Mechanism meanings:\n" + "\n".join(described))
        if mode.name == "IMAGE_PREMISE":
            return "\n".join(out)
        lines = []
        for b in chosen:
            entry = self._words.get(b)
            if entry is None:
                continue
            terms = ", ".join(self._familiar(entry.terms)[:10])
            verbs = ", ".join(self._familiar(entry.verbs)[:10])
            lines.append(f"- {b}: {terms}" + (f"; verbs: {verbs}" if verbs else ""))
        if lines:
            out.append("Lexical material (WordNet, VerbNet; optional vocabulary for the mechanisms, use only what helps):\n" + "\n".join(lines))
        if mode.name in ("CREATIVE_WRITING", "RHETORICAL_REFRAME"):
            lines = []
            for b in chosen:
                hits: List[Tuple[_Idiom, float]] = [(r, r.cosines[b]) for r in self._idiom_rows
                                                    if b in r.cosines and r.cosines[b] >= self.idiom_min_cosine]
                slots: Dict[str, Tuple[_Idiom, float]] = {}  # one slot per idiom, whatever its capitalisation
                for hit in sorted(hits, key=lambda h: h[1], reverse=True):
                    slots.setdefault(hit[0].text.lower(), hit)
                hits = list(slots.values())[:4]
                if hits:
                    lines.append(f"- {b}: " + "; ".join(f'"{r.text}"' + (f" ({r.meaning})" if r.meaning else "") for r, _ in hits))
            if lines:
                out.append(f"Idioms (IdiomKB, matched to each mechanism by embedding at cosine >= {kotlin_double(self.idiom_min_cosine)}; noisy, optional, use only a fit):\n" + "\n".join(lines))
        return "\n".join(out)
