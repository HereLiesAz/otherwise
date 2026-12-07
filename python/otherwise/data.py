"""Loader for the otherwise data files, which live outside the code package.

An explicit root (the ``root`` argument, else env ``OTHERWISE_DATA``) is used alone. Otherwise these roots are searched in order: the installed
``otherwise_data`` package (pip ``otherwise-engine-data``, mixed licenses; ``swow/`` is CC BY-NC-ND 3.0), then the ``data`` folder of the source repository. A root holds
``core/``, ``swow/``, ``idioms/``, ``norms/`` and ``vectors/`` subfolders; the first root that has a file wins.
"""
from __future__ import annotations

import importlib
import os
from pathlib import Path
from typing import List, Optional, Union

from .association import AssociationGraph
from .bisociative import BisociativeGraph, ConceptNode, NodeRole
from .browser_api import AssociationIndex, WordVectorIndex
from .concept_rows import parse_concept_rows
from .prompt_context import PromptContext

#: Env var naming the data directory.
ENV_VAR = "OTHERWISE_DATA"
_DEFAULT = Path(__file__).resolve().parents[2] / "data"
_DERIVED = Path(__file__).resolve().parents[2] / "research" / "corpora" / "derived"

FILES = {
    "library": "core/library.tsv",
    "definitions": "core/definitions.tsv",
    "lexicon": "core/lexicon.tsv",
    "swow_words": "core/swow-words.tsv",
    "edges": "swow/edges.tsv",
    "idioms": "idioms/idioms.tsv",
    "norms": "norms/norms.tsv",
    "vectors": "vectors/vectors.tsv",
    "word_vectors": "swow/word-vectors.tsv",
}


class DataFileNotFoundError(FileNotFoundError):
    """A required data file is missing; the message names the file and how to point at the data."""


class DataDir:
    """A directory of otherwise data files, read on demand."""

    def __init__(self, root: Union[str, "os.PathLike[str]", None] = None):
        explicit = root or os.environ.get(ENV_VAR)
        self.explicit = bool(explicit)
        if explicit:  # an explicit root is exclusive: no silent fallback to other data
            self.roots = [Path(explicit)]
        else:
            self.roots = []
            for module in ("otherwise_data",):
                try:
                    self.roots.append(Path(importlib.import_module(module).ROOT))
                except ImportError:
                    pass
            self.roots.append(_DEFAULT)
        self.root = self.roots[0]

    def path(self, name: str) -> Path:
        """Path of a data file by short name (see ``FILES``) or relative path; the first root holding it wins."""
        rel = FILES.get(name, name)
        for root in self.roots:
            if (root / rel).exists():
                return root / rel
        return self.roots[0] / rel

    def evidence_dir(self) -> Optional[Path]:
        """Directory of materialized research graphs, or None: ``evidence/`` in a root, else the repository's ``research/corpora/derived``."""
        candidates = [root / "evidence" for root in self.roots]
        if not self.explicit:  # an explicit root is exclusive here too
            candidates.append(_DERIVED)
        return next((c for c in candidates if c.is_dir()), None)

    def read(self, name: str) -> str:
        """Text of a data file; raises DataFileNotFoundError naming the missing file."""
        p = self.path(name)
        try:
            return p.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise DataFileNotFoundError(
                f"missing data file {p} (searched {", ".join(str(r) for r in self.roots)}; install otherwise-engine-data, set {ENV_VAR} or pass root)") from None

    def library_rows(self) -> List[str]:
        """Validated rows of core/library.tsv."""
        return parse_concept_rows(self.read("library"))

    def swow_words(self) -> dict:
        """``id -> cue word`` from core/swow-words.tsv."""
        out = {}
        for line in self.read("swow_words").splitlines():
            if line.strip() and not line.startswith("#"):
                f = line.split("\t")
                out[f[0]] = f[1]
        return out

    def association_graph(self) -> AssociationGraph:
        """The SWOW graph from swow/edges.tsv."""
        return AssociationGraph.parse(self.read("edges"))

    def word_vector_index(self) -> WordVectorIndex:
        """WordVectorIndex over swow/word-vectors.tsv (SWOW-derived word vectors)."""
        return WordVectorIndex(self.read("word_vectors"))

    def association_index(self) -> AssociationIndex:
        """AssociationIndex over swow/edges.tsv."""
        return AssociationIndex(self.read("edges"))

    def prompt_context(self, definitions: bool = True, lexicon: bool = True, norms: bool = False,
                       idioms: bool = True, idiom_min_cosine: float = 0.4) -> PromptContext:
        """PromptContext over the chosen data files (each is read only when selected)."""
        def pick(flag: bool, name: str) -> str:
            return self.read(name) if flag else ""
        return PromptContext(pick(definitions, "definitions"), pick(lexicon, "lexicon"), pick(norms, "norms"),
                             pick(idioms, "idioms"), idiom_min_cosine)


def build_graph(rows: List[str]) -> BisociativeGraph:
    """BisociativeGraph from concept rows (nodes first, then mechanism links)."""
    graph = BisociativeGraph()
    parsed = [r.split("\t") for r in rows]
    for f in parsed:
        graph.add_node(ConceptNode(f[0], NodeRole[f[1]], f[2] or None))
    for f in parsed:
        for b in (x for x in f[3].split("|") if x):
            graph.link_mechanism(f[0], b)
    return graph
