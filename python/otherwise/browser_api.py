"""String-in/string-out API mirroring the Kotlin/JS ``BrowserApi`` exports, in snake_case."""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence

from ._fmt import js_number, u16
from .association import AssociationGraph, association_costs
from .bisociative import BisociativeGraph, ConceptNode, NodeRole, StructuralGap
from .concept_rows import parse_concept_rows as _parse_rows
from .prompt_context import PromptContext
from .word_vectors import WordVectors, word_vector_rows
from .synthesis import SynthesisMode, synthesis_instruction, synthesis_prompt


def rank_associations(rows: Sequence[str], observations: Sequence[str], embeddings: Sequence[str] = (),
                      remoteness: Sequence[str] = (), remoteness_weight: float = 0.0,
                      word_vectors: Sequence[str] = ()) -> List[str]:
    """Rank every PROBLEM_TENSION x DOMAIN_VEHICLE pair.

    ``rows``: ``id<TAB>ROLE<TAB>domain<TAB>bridges``; ``observations``: two tab-separated ids per use;
    ``embeddings``: ``id<TAB>v1,v2,...`` from one encoder; ``remoteness``: ``anchor<TAB>remote<TAB>cost``
    (see AssociationIndex.costs); ``word_vectors``: ``id<TAB>v1,v2,...`` from WordVectorIndex.rows, whose cosine
    distance decides a pair that has them on both sides (any other pair falls back to ``embeddings``). Returns tab-joined lines: anchor, remote, novelty, observed count,
    shared mechanisms, optional cosine distance, optional association cost (numbers in JS format).
    """
    graph = BisociativeGraph()
    parsed = []
    for r in rows:
        f = r.split("\t")
        if len(f) != 4:
            raise ValueError(f"concept row needs 4 fields: {r!r}")
        parsed.append(f)
    vectors: Dict[str, List[float]] = {}
    known = {f[0] for f in parsed}
    dimension: Optional[int] = None
    for row in embeddings:
        f = row.split("\t")
        if not (len(f) == 2 and f[0] in known and f[0] not in vectors):
            raise ValueError(f"embedding row needs a known, unique id: {row[:40]!r}")
        values = [float(x) for x in f[1].split(",")]
        if not values or not all(math.isfinite(v) for v in values) or not any(v != 0.0 for v in values):
            raise ValueError(f"embedding for {f[0]!r} must be finite and non-zero")
        if dimension is None:
            dimension = len(values)
        if len(values) != dimension:
            raise ValueError(f"embedding for {f[0]!r} has dimension {len(values)}, expected {dimension}")
        vectors[f[0]] = values
    word_vecs: Dict[str, List[float]] = {}
    word_dimension: Optional[int] = None
    for row in word_vectors:
        f = row.split("\t")
        if not (len(f) == 2 and f[0] in known and f[0] not in word_vecs):
            raise ValueError(f"word vector row needs a known, unique id: {row[:40]!r}")
        values = [float(x) for x in f[1].split(",")]
        if not values or not all(math.isfinite(v) for v in values) or not any(v != 0.0 for v in values):
            raise ValueError(f"word vector for {f[0]!r} must be finite and non-zero")
        if word_dimension is None:
            word_dimension = len(values)
        if len(values) != word_dimension:
            raise ValueError(f"word vector for {f[0]!r} has dimension {len(values)}, expected {word_dimension}")
        word_vecs[f[0]] = values
    for f in parsed:
        graph.add_node(ConceptNode(f[0], NodeRole[f[1]], f[2] or None, vectors.get(f[0]), word_vecs.get(f[0])))
    for f in parsed:
        for bridge in (b for b in f[3].split("|") if b):
            graph.link_mechanism(f[0], bridge)
    ids = {c.id for c in graph.concepts()}
    for observation in observations:
        pair = observation.split("\t")
        if len(pair) == 2 and pair[0] in ids and pair[1] in ids:
            graph.add_edge(pair[0], pair[1])
    for entry in remoteness:
        f = entry.split("\t")
        if not (len(f) == 3 and f[0] in ids and f[1] in ids):
            raise ValueError(f"remoteness row needs known ids and a cost: {entry!r}")
        graph.set_associative_cost(f[0], f[1], float(f[2]))
    gaps: List[StructuralGap] = []
    for anchor in (c for c in graph.concepts() if c.role == NodeRole.PROBLEM_TENSION):
        gaps.extend(graph.find_structural_gaps(anchor.id, NodeRole.DOMAIN_VEHICLE, len(rows), math.inf,
                                               remoteness_weight=remoteness_weight))
    gaps.sort(key=lambda g: (-g.novelty_score, u16(g.node_a.id), u16(g.node_b.id)))
    return ["\t".join([
        g.node_a.id, g.node_b.id, js_number(g.novelty_score), js_number(g.observed_cooccurrence),
        "|".join(g.shared_bridges),
        "" if g.semantic_distance is None else js_number(g.semantic_distance),
        "" if g.associative_cost is None else js_number(g.associative_cost),
    ]) for g in gaps]


def synthesis_instruction_for(mode: str, rhetorical_device: str = "chiasmus") -> str:
    """Instruction for a mode name (e.g. PROBLEM_SOLVING); unknown names raise KeyError."""
    return synthesis_instruction(SynthesisMode[mode], rhetorical_device)


def image_synthesis_instruction() -> str:
    """The IMAGE_PREMISE instruction (mirrors the JS ``imageSynthesisInstruction``)."""
    return synthesis_instruction(SynthesisMode.IMAGE_PREMISE)


def _gap(anchor: str, remote: str, bridges: str) -> StructuralGap:
    return StructuralGap(ConceptNode(anchor), ConceptNode(remote), 0.0, 0.0,
                         [b for b in bridges.split("|") if b], None, True)


def synthesis_prompt_for(anchor: str, remote: str, bridges: str, mode: str, rhetorical_device: str = "chiasmus") -> str:
    """Prompt for a ranked pair; ``bridges`` are pipe-separated mechanism ids."""
    return synthesis_prompt(_gap(anchor, remote, bridges), SynthesisMode[mode], rhetorical_device)


def synthesis_context_for(mode: str, bridges: str, definitions: str = "", lexicon: str = "", norms: str = "",
                          idioms: str = "", idiom_min_cosine: float = 0.4) -> str:
    """Reference blocks for pipe-separated bridges. Arguments are raw TSV texts ("" when not needed)."""
    return PromptContext(definitions, lexicon, norms, idioms, idiom_min_cosine).blocks(
        [b for b in bridges.split("|") if b], SynthesisMode[mode])


def synthesis_prompt_with_context(anchor: str, remote: str, bridges: str, mode: str, rhetorical_device: str = "chiasmus",
                                  definitions: str = "", lexicon: str = "", norms: str = "", idioms: str = "",
                                  idiom_min_cosine: float = 0.4) -> str:
    """synthesis_prompt_for followed by the context blocks."""
    return synthesis_prompt(_gap(anchor, remote, bridges), SynthesisMode[mode], rhetorical_device,
                            PromptContext(definitions, lexicon, norms, idioms, idiom_min_cosine))


def parse_concept_rows(text: str) -> List[str]:
    """Parse and validate concept row text; raises ValueError with the offending line named."""
    return _parse_rows(text)


class AssociationIndex:
    """A parsed word-association graph. Build once from the edges text, then query."""

    def __init__(self, edges: str):
        self._graph = AssociationGraph.parse(edges)

    @property
    def words(self) -> int:
        """Number of words in the graph."""
        return self._graph.size

    def costs(self, words: str, rows: Sequence[str]) -> List[str]:
        """``anchor<TAB>remote<TAB>cost`` for every tension x vehicle with cue words (``id<TAB>word`` text) and a path."""
        return association_costs(self._graph, words, list(rows))

    def path(self, a: str, b: str) -> str:
        """``hops<TAB>cost<TAB>w1 > w2 > ...``, or "" when there is no path in the stored edges."""
        p = self._graph.path(a, b)
        return "" if p is None else f"{p.hops}\t{js_number(p.cost)}\t{' > '.join(p.chain)}"

    def near(self, word: str, count: int = 15) -> List[str]:
        """``word<TAB>strength`` lines, strongest first."""
        return [f"{w}\t{js_number(s)}" for w, s in self._graph.near(word, count)]

    def cosine(self, a: str, b: str) -> float:
        """Cosine of response vectors, or NaN when either word is not a cue."""
        c = self._graph.response_cosine(a, b)
        return math.nan if c is None else c


class WordVectorIndex:
    """SWOW-derived word vectors. Build once from ``swow/word-vectors.tsv``, then query."""

    def __init__(self, table: str):
        self._vectors = WordVectors.parse(table)

    @property
    def words(self) -> int:
        """Number of words in the table."""
        return self._vectors.size

    @property
    def dimension(self) -> int:
        """Vector length."""
        return self._vectors.dimension

    def rows(self, words: str, rows: Sequence[str]) -> List[str]:
        """``id<TAB>v1,v2,...`` for every concept whose cue word (``id<TAB>word`` text) is in the table; feed to rank_associations as word_vectors."""
        return word_vector_rows(self._vectors, words, list(rows))

    def cosine(self, a: str, b: str) -> float:
        """Cosine similarity of two words, or NaN when either is not in the table."""
        c = self._vectors.cosine(a, b)
        return math.nan if c is None else c
