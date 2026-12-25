"""Typed concept graph and structural-gap ranking (port of BisociativeGraph.kt)."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace
from enum import Enum
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from ._fmt import kotlin_double, u16


class NodeRole(Enum):
    """Functional roles constrain associations independently of lexical similarity."""

    DOMAIN_VEHICLE = "DOMAIN_VEHICLE"
    PROBLEM_TENSION = "PROBLEM_TENSION"
    RHETORICAL_DEVICE = "RHETORICAL_DEVICE"
    MECHANISM_BRIDGE = "MECHANISM_BRIDGE"
    CONCEPT = "CONCEPT"


@dataclass(frozen=True)
class ConceptNode:
    """A concept. Optional embeddings must come from one genuine model and dimension.

    ``word_vector`` is the cue word's SWOW-derived vector (see :class:`otherwise.WordVectors`); when both concepts of
    a pair have one it decides the pair's semantic distance, otherwise the encoder ``embedding`` does.
    """

    id: str
    role: NodeRole = NodeRole.CONCEPT
    domain: Optional[str] = None
    embedding: Optional[Sequence[float]] = None
    word_vector: Optional[Sequence[float]] = None


@dataclass(frozen=True)
class StructuralGap:
    """A candidate with inspectable novelty and coherence evidence; missing distances are None (unknown)."""

    node_a: ConceptNode
    node_b: ConceptNode
    novelty_score: float
    observed_cooccurrence: float
    shared_bridges: List[str]
    semantic_distance: Optional[float]
    cross_domain: bool
    #: Raw word-association cost (higher = more remote), or None when unknown.
    associative_cost: Optional[float] = None


_STOP = frozenset(
    "the and for from with that this those these was were are been being have had has but not all any what when "
    "where why how which who would could should can may might will than then once after before while only there".split(" ")
)
_TOKEN_SPLIT = re.compile(r"[^a-z0-9']+")


def _default_tokenize(value: str) -> List[str]:
    return [t for t in _TOKEN_SPLIT.split(value.lower()) if len(t) > 2 and t not in _STOP]


def _finite(x: float) -> bool:
    return math.isfinite(x)


def _key(a: str, b: str) -> Tuple[str, str]:
    return (a, b) if a <= b else (b, a)


class BisociativeGraph:
    """Undirected typed concept graph; observed co-occurrence and curated mechanism edges stay separate.

    Mutable and intended for a single owner/thread.
    """

    def __init__(self) -> None:
        self._nodes: Dict[str, ConceptNode] = {}
        self._observed: Dict[Tuple[str, str], float] = {}
        self._mechanisms: Dict[str, Dict[str, None]] = {}  # insertion-ordered set
        self._associative: Dict[Tuple[str, str], float] = {}

    def add_node(self, node: ConceptNode) -> None:
        """Insert or replace metadata without discarding existing edges."""
        if is_blank_id(node.id):
            raise ValueError("Blank concept")
        emb = node.embedding
        if emb is not None and (len(emb) == 0 or not all(_finite(x) for x in emb)):
            raise ValueError("Embedding must contain finite values")
        wv = node.word_vector
        if wv is not None and (len(wv) == 0 or not all(_finite(x) for x in wv)):
            raise ValueError("Word vector must contain finite values")
        self._nodes[node.id] = replace(node, embedding=None if emb is None else list(emb),
                                       word_vector=None if wv is None else list(wv))

    def add_edge(self, source: str, target: str, weight_delta: float = 1.0) -> None:
        """Increment evidence of a pair's observed use. A self-pair is ignored."""
        if is_blank_id(source) or is_blank_id(target) or not _finite(weight_delta) or not weight_delta > 0:
            raise ValueError("Invalid edge")
        if source == target:
            return
        for n in (source, target):
            if n not in self._nodes:
                self.add_node(ConceptNode(n))
        pair = _key(source, target)
        weight = self._observed.get(pair, 0.0) + weight_delta
        if not _finite(weight):
            raise ValueError("Edge weight overflow")
        self._observed[pair] = weight

    def set_associative_cost(self, a: str, b: str, cost: float) -> None:
        """Record the word-association cost between two concepts. Unknown pairs stay unknown."""
        if not (a in self._nodes and b in self._nodes and _finite(cost) and cost >= 0):
            raise ValueError("Unknown concept or invalid cost")
        self._associative[_key(a, b)] = cost

    def link_mechanism(self, concept: str, bridge: str) -> None:
        """Assert a concept's relationship to a MECHANISM_BRIDGE node."""
        node = self._nodes.get(bridge)
        if not (concept != bridge and concept in self._nodes and node is not None and node.role == NodeRole.MECHANISM_BRIDGE):
            raise ValueError(f"Cannot link {concept!r} to mechanism {bridge!r}")
        self._mechanisms.setdefault(concept, {})[bridge] = None

    def ingest_text(self, text: str, window_size: int = 4, tokenize: Callable[[str], List[str]] = _default_tokenize) -> None:
        """Record co-occurrence from prose over a bounded sliding window (no causal claim, no embedding)."""
        if not 2 <= window_size <= 64:
            raise ValueError("window_size must be in 2..64")
        tokens = [t for t in tokenize(text) if t.strip()]
        for t in tokens:
            if t not in self._nodes:
                self.add_node(ConceptNode(t))
        if not tokens:
            return
        width = min(window_size, len(tokens))
        for start in range(len(tokens) - width + 1):
            window = list(dict.fromkeys(tokens[start:start + width]))
            for i in range(len(window)):
                for j in range(i + 1, len(window)):
                    self.add_edge(window[i], window[j])

    def concepts(self) -> List[ConceptNode]:
        """Current node values in insertion order."""
        return list(self._nodes.values())

    def detect_communities(self, iterations: int = 15) -> Dict[str, str]:
        """Deterministic weighted label propagation over observed edges (not Louvain)."""
        if iterations < 0:
            raise ValueError("iterations must be >= 0")
        labels = {k: k for k in self._nodes}
        adjacency: Dict[str, List[Tuple[str, float]]] = {k: [] for k in self._nodes}
        for (a, b), weight in self._observed.items():
            adjacency[a].append((b, weight))
            adjacency[b].append((a, weight))
        for _ in range(iterations):
            changed = False
            for node_id in sorted(self._nodes, key=u16):
                scores: Dict[str, float] = {}
                for neighbor, weight in adjacency[node_id]:
                    label = labels[neighbor]
                    scores[label] = scores.get(label, 0.0) + weight
                if not scores:
                    continue
                best = min(scores.items(), key=lambda kv: (-kv[1], u16(kv[0])))[0]
                if labels[node_id] != best:
                    labels[node_id] = best
                    changed = True
            if not changed:
                break
        return dict(labels)

    def find_structural_gaps(
        self,
        source_id: str,
        target_role: Optional[NodeRole] = None,
        top_k: int = 10,
        max_cooccurrence: float = 0.0,
        require_bridge: bool = True,
        require_cross_domain: bool = True,
        remoteness_weight: float = 0.0,
    ) -> List[StructuralGap]:
        """Rank constrained structural gaps from an anchor.

        Defaults exclude directly observed pairs and require a shared typed mechanism. Cross-domain
        filtering applies when both domains are known. A positive ``remoteness_weight`` adds
        weight x remoteness (association cost scaled to [0,1] between the 10th and 90th percentile
        of this source's candidates); pairs without a recorded cost add nothing. For a pair whose distance came from
        SWOW word vectors, SWOW is already counted once, so only the part of its scaled cost above its scaled
        word-vector distance (same percentile scaling over such candidates) is added, never less than 0.
        """
        if top_k < 0 or max_cooccurrence < 0 or math.isnan(max_cooccurrence):
            raise ValueError("Invalid top_k or max_cooccurrence")
        if not (_finite(remoteness_weight) and remoteness_weight >= 0):
            raise ValueError("remoteness_weight must be finite and not negative")
        source = self._nodes.get(source_id)
        if source is None:
            return []
        source_bridges = self._mechanisms.get(source_id, {})
        communities = self.detect_communities()
        candidates: List[StructuralGap] = []
        from_swow = set()  # candidates whose distance came from SWOW word vectors
        for cand in self._nodes.values():
            if cand.id == source_id or cand.role == NodeRole.MECHANISM_BRIDGE:
                continue
            if target_role is not None and cand.role != target_role:
                continue
            known = source.domain is not None and cand.domain is not None
            cross = known and source.domain != cand.domain
            if require_cross_domain and known and not cross:
                continue
            freq = self._observed.get(_key(source_id, cand.id), 0.0)
            if freq > max_cooccurrence:
                continue
            cand_bridges = self._mechanisms.get(cand.id, {})
            shared = sorted(b for b in source_bridges if b in cand_bridges)
            if require_bridge and not shared:
                continue
            distance = cosine_distance(source.word_vector, cand.word_vector)
            if distance is not None:
                from_swow.add(cand.id)
            else:
                distance = cosine_distance(source.embedding, cand.embedding)
            separate = cross if known else communities[source_id] != communities[cand.id]
            # Rarity is observed evidence, not a calibrated probability; structural support is
            # bounded so generic mechanisms cannot overwhelm the novelty objective.
            novelty = 1.0 / (1.0 + freq) + (0.5 if separate else 0.0) + (distance or 0.0) * 0.5 + min(len(shared), 3) * 0.1
            candidates.append(StructuralGap(source, cand, novelty, freq, shared, distance, cross,
                                            self._associative.get(_key(source_id, cand.id))))
        scale = _percentile_scale([g.associative_cost for g in candidates if g.associative_cost is not None]) if remoteness_weight > 0.0 else None
        dist_scale = _percentile_scale([g.semantic_distance for g in candidates if g.node_b.id in from_swow]) if scale is not None else None
        scored = []
        for gap in candidates:
            if scale is None or gap.associative_cost is None:
                scored.append(gap)
                continue
            remote = scale(gap.associative_cost)
            if gap.node_b.id in from_swow:
                # SWOW already counted once through the word-vector distance: only the remoteness it does not show adds.
                # With fewer than two such candidates that excess cannot be measured, so nothing adds.
                remote = 0.0 if dist_scale is None else max(0.0, remote - dist_scale(gap.semantic_distance))
            scored.append(replace(gap, novelty_score=gap.novelty_score + remoteness_weight * remote))
        scored.sort(key=lambda g: (-g.novelty_score, u16(g.node_b.id)))
        return scored[:top_k]

    def export_to_gexf(self) -> str:
        """Export the graph for Gephi/Cytoscape, including both edge kinds."""
        parts = ['<?xml version="1.0" encoding="UTF-8"?><gexf xmlns="http://www.gexf.net/1.2draft" version="1.2">'
                 '<graph mode="static" defaultedgetype="undirected"><nodes>']
        for node_id, node in self._nodes.items():
            parts.append(f'<node id="{_xml(node_id)}" label="{_xml(node_id + " [" + node.role.name + "]")}"/>')
        parts.append("</nodes><edges>")
        index = 0
        for (a, b), weight in self._observed.items():
            parts.append(f'<edge id="{index}" source="{_xml(a)}" target="{_xml(b)}" label="cooccurrence" weight="{kotlin_double(weight)}"/>')
            index += 1
        for concept, bridges in self._mechanisms.items():
            for bridge in bridges:
                parts.append(f'<edge id="{index}" source="{_xml(concept)}" target="{_xml(bridge)}" label="mechanism" weight="1"/>')
                index += 1
        parts.append("</edges></graph></gexf>")
        return "".join(parts)


def is_blank_id(value: str) -> bool:
    """True for an empty or whitespace-only identifier."""
    return not value.strip()


def _xml(value: str) -> str:
    return (value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&apos;"))


def _percentile_scale(costs: List[float]) -> Optional[Callable[[float], float]]:
    """Map a cost to [0,1] between the 10th and 90th percentile of ``costs`` (the maximum when ten or fewer);
    None when fewer than two."""
    if len(costs) < 2:
        return None
    s = sorted(costs)
    # Ten or fewer costs have no 90th percentile: span the whole range rather than collapse onto the median.
    low = s[int((len(s) - 1) * 0.1)]
    high = s[-1] if len(s) <= 10 else s[int((len(s) - 1) * 0.9)]
    return lambda cost: 0.0 if high <= low else min(1.0, max(0.0, (cost - low) / (high - low)))


def cosine_distance(a: Optional[Sequence[float]], b: Optional[Sequence[float]]) -> Optional[float]:
    """Cosine distance in [0,2] for real compatible vectors; None for absent, mismatched or zero vectors.

    Coordinates are scaled by their max magnitude before accumulation to avoid overflow.
    """
    if a is None or b is None or len(a) == 0 or len(a) != len(b):
        return None
    if not all(_finite(x) for x in a) or not all(_finite(x) for x in b):
        return None
    scale_a = max(abs(x) for x in a)
    scale_b = max(abs(x) for x in b)
    if scale_a == 0.0 or scale_b == 0.0:
        return None
    dot = aa = bb = 0.0
    for p, q in zip(a, b):
        x, y = p / scale_a, q / scale_b
        dot += x * y
        aa += x * x
        bb += y * y
    return 1.0 - min(1.0, max(-1.0, dot / math.sqrt(aa * bb)))
