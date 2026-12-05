"""Synthesis instructions and provider-neutral prompt assembly (port of Synthesis.kt)."""
from __future__ import annotations

from enum import Enum
from typing import Optional

from .bisociative import StructuralGap
from .prompt_context import PromptContext


class SynthesisMode(Enum):
    """One graph can drive four output contracts without choosing a model or transport."""

    PROBLEM_SOLVING = "PROBLEM_SOLVING"
    RHETORICAL_REFRAME = "RHETORICAL_REFRAME"
    CREATIVE_WRITING = "CREATIVE_WRITING"
    IMAGE_PREMISE = "IMAGE_PREMISE"


def synthesis_instruction(mode: SynthesisMode, rhetorical_device: str = "chiasmus") -> str:
    """Application-owned synthesis instruction. The gap is evidence, not proof an analogy is valid."""
    if mode == SynthesisMode.PROBLEM_SOLVING:
        return "Extract three causal principles from the remote domain, map them onto the problem, and propose two interventions. Explain the mechanism and limitations; do not invent evidence."
    if mode == SynthesisMode.RHETORICAL_REFRAME:
        return f"Identify the shared tension. Write three sentences introducing the distant vehicle, pivoting to the thesis through the shared mechanism, and closing with the rhetorical device: {rhetorical_device}. Do not distort the underlying facts."
    if mode == SynthesisMode.IMAGE_PREMISE:
        return ("Use the shared mechanism as a hidden conceptual connection. Invent one specific unresolved, visually underdetermined premise. "
                "Do not require either domain's objects, imagery, vocabulary, or a prescribed metaphor. Do not merely combine the two labels.")
    return "Convey the anchor indirectly through the remote domain's mechanics and sensory vocabulary. Avoid direct emotional synonyms and stock imagery; use subtext."


def synthesis_prompt(gap: StructuralGap, mode: SynthesisMode, rhetorical_device: str = "chiasmus",
                     context: Optional[PromptContext] = None) -> str:
    """Assemble a provider-neutral prompt. It makes no network request and does not validate a synthesis.

    With a ``context``, mechanism meanings (and, outside IMAGE_PREMISE, lexical material and idioms) follow the evidence.
    """
    shared = "; ".join(gap.shared_bridges) or "No typed mechanism established; treat the analogy as a hypothesis."
    text = (synthesis_instruction(mode, rhetorical_device) + "\nAnchor: " + gap.node_a.id +
            "\nRemote domain: " + gap.node_b.id + "\nShared mechanisms: " + shared)
    if context is not None:
        blocks = context.blocks(gap.shared_bridges, mode)
        if blocks:
            text += "\n" + blocks
    return text
