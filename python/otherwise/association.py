"""Word-association graph (port of AssociationGraph.kt): cheapest chains, near words, response cosine."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from ._fmt import is_blank, js_number, kotlin_lines, u16


@dataclass(frozen=True)
class AssociationPath:
    """Cheapest chain between two words; ``cost`` is the sum of -ln(strength) along ``chain``."""

    hops: int
    cost: float
    chain: List[str]


class _MinHeap:
    """Binary min-heap on cost only, identical to the Kotlin one so equal-cost ties resolve the same way."""

    def __init__(self) -> None:
        self.costs: List[float] = []
        self.words: List[str] = []

    def __bool__(self) -> bool:
        return bool(self.costs)

    def _swap(self, a: int, b: int) -> None:
        self.costs[a], self.costs[b] = self.costs[b], self.costs[a]
        self.words[a], self.words[b] = self.words[b], self.words[a]

    def push(self, cost: float, word: str) -> None:
        self.costs.append(cost)
        self.words.append(word)
        i = len(self.costs) - 1
        while i > 0:
            p = (i - 1) // 2
            if self.costs[p] <= self.costs[i]:
                break
            self._swap(p, i)
            i = p

    def pop(self) -> Tuple[float, str]:
        top = (self.costs[0], self.words[0])
        last = len(self.costs) - 1
        self.costs[0], self.words[0] = self.costs[last], self.words[last]
        self.costs.pop()
        self.words.pop()
        i = 0
        while True:
            s = i
            for c in (2 * i + 1, 2 * i + 2):
                if c < len(self.costs) and self.costs[c] < self.costs[s]:
                    s = c
            if s == i:
                break
            self._swap(s, i)
            i = s
        return top


class AssociationGraph:
    """Word-association graph built from ``cue<TAB>response<TAB>strength`` rows.

    Associations count both ways when searching (strongest stored direction wins). A higher path
    cost means a more remote pair; "no path" means none through the stored edges. Remoteness here
    is lay word association: evidence, never proof of a valid analogy.
    """

    def __init__(self, undirected: Dict[str, Dict[str, float]], responses: Dict[str, Dict[str, float]]):
        self._undirected = undirected
        self._responses = responses

    @property
    def size(self) -> int:
        """Number of words in the graph."""
        return len(self._undirected)

    def __contains__(self, word: str) -> bool:
        return word.lower() in self._undirected

    def near(self, word: str, count: int = 15) -> List[Tuple[str, float]]:
        """Strongest associates of ``word``, strongest first (ties by word)."""
        items = self._undirected.get(word.lower(), {}).items()
        return sorted(items, key=lambda kv: (-kv[1], u16(kv[0])))[: max(count, 0)]

    def costs_from(self, source: str) -> Dict[str, float]:
        """Cheapest cost from ``source`` to every reachable word (one Dijkstra run)."""
        return self._search(source.lower(), None)[0]

    def path(self, from_word: str, to_word: str) -> Optional[AssociationPath]:
        """Cheapest chain between two words, or None when either is unknown or unreachable."""
        x, y = from_word.lower(), to_word.lower()
        if x not in self._undirected or y not in self._undirected:
            return None
        dist, prev = self._search(x, y)
        if y not in dist:
            return None
        chain = [y]
        while chain[0] != x:
            chain.insert(0, prev[chain[0]])
        return AssociationPath(len(chain) - 1, dist[y], chain)

    def direct(self, cue: str, response: str) -> float:
        """Direct strength of ``cue`` giving ``response``, or 0."""
        return self._responses.get(cue.lower(), {}).get(response.lower(), 0.0)

    def response_cosine(self, a: str, b: str) -> Optional[float]:
        """Cosine of the two words' response vectors, or None when either is not a cue here."""
        va, vb = self._responses.get(a.lower()), self._responses.get(b.lower())
        if va is None or vb is None:
            return None
        dot = na = nb = 0.0
        for k, x in va.items():
            na += x * x
            if k in vb:
                dot += x * vb[k]
        for x in vb.values():
            nb += x * x
        return None if na == 0.0 or nb == 0.0 else dot / math.sqrt(na * nb)

    def _search(self, source: str, target: Optional[str]):
        dist: Dict[str, float] = {}
        prev: Dict[str, str] = {}
        if source not in self._undirected:
            return dist, prev
        dist[source] = 0.0
        heap = _MinHeap()
        heap.push(0.0, source)
        while heap:
            d, u = heap.pop()
            if d > dist.get(u, math.inf):
                continue
            if u == target:
                break
            for v, w in self._undirected[u].items():
                nxt = d - math.log(w)
                if nxt < dist.get(v, math.inf):
                    dist[v] = nxt
                    prev[v] = u
                    heap.push(nxt, v)
        return dist, prev

    @classmethod
    def parse(cls, edges_tsv: str) -> "AssociationGraph":
        """Parse ``cue<TAB>response<TAB>strength[<TAB>...]`` rows; a header row (non-numeric strength) is skipped.

        Raises ValueError when no edges are found.
        """
        undirected: Dict[str, Dict[str, float]] = {}
        responses: Dict[str, Dict[str, float]] = {}

        def add(u: str, v: str, w: float) -> None:
            m = undirected.setdefault(u, {})
            m[v] = max(m.get(v, 0.0), w)

        for line in kotlin_lines(edges_tsv):
            if not line or line.startswith("#"):
                continue
            f = line.split("\t")
            if len(f) < 3:
                continue
            try:
                w = float(f[2])
            except ValueError:
                continue
            # Strengths are probabilities: w > 1 makes -ln(w) negative and Dijkstra loops forever.
            if not math.isfinite(w) or w <= 0.0 or w > 1.0:
                continue
            add(f[0], f[1], w)
            add(f[1], f[0], w)
            responses.setdefault(f[0], {})[f[1]] = w
        if not undirected:
            raise ValueError("No association edges found")
        return cls(undirected, responses)


def association_costs(graph: AssociationGraph, words: str, rows: List[str]) -> List[str]:
    """Cheapest association cost for every (tension, vehicle) pair whose concepts are both in the graph.

    A concept with no entry in ``words`` is looked up by its id.

    ``rows`` are concept rows (``id<TAB>ROLE<TAB>domain<TAB>bridges``); ``words`` is ``id<TAB>word`` text.
    Returns ``anchor<TAB>remote<TAB>cost`` lines; pairs with a word not in the graph, or no path, are omitted.
    """
    cue: Dict[str, str] = {}
    for line in kotlin_lines(words):
        if is_blank(line) or line.startswith("#"):
            continue
        f = line.split("\t")
        if len(f) >= 2:
            cue[f[0]] = f[1].lower()
    parsed = [r.split("\t") for r in rows]
    vehicles = [p[0] for p in parsed if p[1] == "DOMAIN_VEHICLE"]
    out: List[str] = []
    for anchor in (p[0] for p in parsed if p[1] == "PROBLEM_TENSION"):
        source = cue.get(anchor, anchor.lower())
        if source not in graph:
            continue
        costs = graph.costs_from(source)
        for vehicle in vehicles:
            word = cue.get(vehicle, vehicle.lower())
            if word not in costs:
                continue
            out.append(f"{anchor}\t{vehicle}\t{js_number(costs[word])}")
    return out
