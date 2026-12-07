"""otherwise-engine: dependency-free Python port of the otherwise engine (Kotlin reference).

Remoteness is lay word association (SWOW) and novelty is observed rarity: both are evidence for a
candidate analogy, never proof that it is valid. Data files live outside this package; see
:class:`otherwise.data.DataDir`.
"""
from .association import AssociationGraph, AssociationPath, association_costs
from .bisociative import (BisociativeGraph, ConceptNode, NodeRole, StructuralGap, cosine_distance)
from .browser_api import (AssociationIndex, WordVectorIndex, image_synthesis_instruction, rank_associations, synthesis_context_for,
                          synthesis_instruction_for, synthesis_prompt_for, synthesis_prompt_with_context)
from .concept_rows import parse_concept_rows
from .data import DataDir, DataFileNotFoundError, build_graph
from .intent import plan_intent
from .prompt_context import LexiconEntry, PromptContext
from .secondary import SecondaryGraph
from .synthesis import SynthesisMode, synthesis_instruction, synthesis_prompt
from .word_vectors import WordVectors, word_vector_rows

__version__ = "0.2.1"

__all__ = [
    "AssociationGraph", "AssociationIndex", "AssociationPath", "BisociativeGraph", "ConceptNode", "DataDir",
    "DataFileNotFoundError", "LexiconEntry", "image_synthesis_instruction", "NodeRole", "PromptContext", "SecondaryGraph", "StructuralGap", "SynthesisMode", "WordVectorIndex", "WordVectors",
    "association_costs", "build_graph", "cosine_distance", "parse_concept_rows",
    "plan_intent", "rank_associations", "synthesis_context_for", "synthesis_instruction", "synthesis_instruction_for",
    "synthesis_prompt", "synthesis_prompt_for", "synthesis_prompt_with_context", "word_vector_rows",
]
