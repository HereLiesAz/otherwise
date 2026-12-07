# Intent discovery

See [AI Slop, 42, and the Monty Hall Paradox](AI-SLOP-42-AND-THE-MONTY-HALL-PARADOX.md) for the hypothesis. This document describes the design and the first implementation, not proof that the hypothesis is true.

## Principle

An instruction to change something is not evidence of what should change. A novel decision can be as arbitrary as a conventional one. Keep possibility discovery and intent discovery separate: the former proposes meaningful alternatives; the latter establishes reasons to choose.

The existing concept graph remains the source of candidates and novelty scores. The intent graph is a separate, task-local graph of alternatives, dimensions, comparisons and observations. It does not reinterpret a novelty score as desirability or turn a whole-output vote into approval of every feature. The caller connects alternative IDs to immutable artifacts and their concept-pair provenance. The engine ranks experiments and returns a decision plan; it does not call a model, alter an artifact, or decide that an experimental output is better.

## Lifecycle

1. Preserve the original as an immutable option and register it as the baseline.
2. Identify the dimensions that could matter to this task. These are hypotheses, not preferences. Supply contrasting options using the existing concept graph and/or explicit directions. An option describes what actually changed; do not invent feature labels or assert that a comparison is controlled merely because a prompt requested it.
3. Replay the task's evidence. Explicit requirements constrain options, explicit delegation allows discretion on named axes, and vague dissatisfaction only opens exploration. An explicit keep instruction becomes a requirement with the baseline's value.
4. When a requirement is unmet, return REFINE and the exact dimensions that need attention. Otherwise, when exploration is requested, rank unshown, feasible comparisons that vary one verified dimension while holding all other declared dimensions constant. If none exists, return ASK or, if discretion was granted, DELEGATE for the named axes only. Do not arbitrarily fill the gaps.
5. Show the comparison without presenting it as an improvement. Record the exposure, then the user's actual response. Allow A, B, neither, tie, uncertainty, or withdrawal. Unverified or multi-dimensional choices remain whole-output evidence, not direction for individual dimensions.
6. Only explicit acceptance changes the baseline. An inferred preference can inform the next experiment or be presented for confirmation; it never becomes an instruction automatically. Repeat until the user accepts, gives direction, delegates, or stops.

The caller controls rendering, model invocation, semantic interpretation of natural language, persistence, and evaluation. The engine receives structured, validated observations; an AI translating feedback must preserve its uncertainty, not silently classify vague criticism as a requirement.

## Evidence changes over time

Every replay starts with unknown axes and reconstructs state from the append-only events, in caller-supplied chronological order. An exposure captures the current axis epoch and the complete background against which the comparison was made. An A/B vote contributes one observation for that unordered pair of values in that background, regardless of presentation order. A second independent exposure can add evidence; editing or withdrawing a vote on the same exposure replaces that evidence rather than adding it again. Repeated comparisons of the same two artifact IDs are rejected. Distinct exposures are not proof of statistical independence.

Neither, tie, uncertainty, and pending responses do not establish a direction. Contradictory votes remain visible as opposing counts; they are not averaged into a new requirement. A changed explicit requirement, new delegation, or explicit reopening advances the axis epoch. Reopening removes the prior requirement or delegation. Old outcomes remain in the record but no longer influence current-axis evidence; a late vote on an old comparison cannot restore an earlier intention. The caller may reopen an axis when a user says their taste has changed. No time-based decay is imposed without evidence that time predicts changing intent.

Evidence is scoped to a particular background, not an entire project or person. A preference for darkness in a simple image does not establish a preference for darkness in a complex image. A new baseline cannot silently reuse comparisons from an incompatible background. The caller may suggest previously observed preferences in another task, but must not import them as requirements. The first implementation has no cross-task transfer or automatic recognition of preference drift. Dimensions and option IDs are immutable within a replay schema; introducing a previously unmodelled dimension requires a new schema/task fork, retaining the old ledger. An eventual schema-evolution layer should preserve original comparison snapshots and explicitly reopen affected evidence instead of retrospectively relabelling it.

## Choosing an experiment

For each eligible, unshown comparison, count current directional votes for each value in the same axis and background. Treat the two possible preference directions as equally plausible before observations. As a provisional planning assumption, a directional response is three times more likely under its corresponding preference hypothesis than under the opposite hypothesis. With counts L and H, the odds of the low value being preferred are 3^(L-H). The next forced-choice response has predicted probability q = 0.25 + 0.5p, where p is the probability under this model. Expected information gain is H(q) - H(0.25), with binary entropy H in bits. The engine emits rounded millionths of a bit and ranks descending, then by fewer directional observations, then comparison ID. This is a heuristic for resolving uncertainty, not a validated measurement of human intent. Neither/tie/uncertainty may invalidate the binary model; the caller can offer a different contrast or ask a direct question instead.

The candidate generator may use otherwise's structural-gap ranking to find unfamiliar possibilities. It must still verify the actual contrast. Novelty is neither information gain nor permission to change the baseline. The existing rank and synthesis APIs remain unchanged.

## Version-one contract

Kotlin: `Intent.plan(axes, options, comparisons, events)`; JS: `intentPlan(...)`; Python: `plan_intent(...)`. The CLI accepts a JSON object with these four arrays of strings on stdin: `otherwise intent`. Each row uses literal tabs (escaped as `\t` in JSON). Identifiers and values are nonempty ASCII letters, digits, `_`, `.`, `:`, or `-`; human labels and artifacts belong to the caller. Inputs belong to one task only. All identifiers are immutable and unique within their kind. Options may omit unknown values; such omissions cannot establish a controlled comparison. At least two distinct values per dimension are required.

| Array | Fields |
|---|---|
| axes | axis ID, pipe-separated value IDs |
| options | option ID, pipe-separated axis=value pairs (empty if unknown) |
| comparisons | comparison ID, left option ID, right option ID, yes/no verified |
| events | event ID, kind, target ID, value (empty when unused) |

A `yes` verification means the caller has checked the actual alternatives and their background, not just their prompts. Unmodelled differences must not be ignored. Options with identical feature values can be different artifacts; caller IDs must identify actual immutable artifacts.

| Event kind | Target | Value |
|---|---|---|
| BASELINE | original option | empty; only once |
| ACCEPT | explicitly accepted option | empty; must satisfy requirements |
| DISSATISFIED / EXPLORE | current baseline (empty before initialization) | empty |
| REQUIRE | axis | required value; keep is the same operation |
| DELEGATE / REOPEN | axis | empty |
| SHOW | comparison | empty; must precede feedback, only once |
| VOTE | shown comparison | A, B, TIE, NEITHER, UNSURE, WITHDRAW |

Result rows:

| Kind | Fields after kind |
|---|---|
| STATE | baseline ID, open/closed request, REFINE/HOLD/EXPLORE/DELEGATE/ASK, pipe-separated mismatched required axes |
| AXIS | axis, REQUIRED/DELEGATED/UNKNOWN, required value or empty, epoch |
| EVIDENCE | axis, lexically lower and higher value IDs, sorted background, lower wins, higher wins |
| OUTCOME | comparison, last vote or PENDING, CURRENT/HISTORICAL/UNATTRIBUTED |
| NEXT | eligible comparison ID, differing axis, information in millionths of a bit, number of directional observations |

UNKNOWN means no explicit requirement or delegation; inspect EVIDENCE separately. CURRENT indicates an exposure has not been superseded by an axis epoch, not that its background matches every future baseline. EVIDENCE rows may refer to multiple backgrounds; only matching rows influence a candidate's ranking. A comparison is attributed only if it was eligible when shown. Feedback on a whole outcome remains available even when attribution is impossible. No inferred or delegated value is added to REQUIRE. NEXT appears only for EXPLORE. HOLD preserves the baseline. ASK means there is no eligible controlled comparison; obtain a meaningful contrast or clarification. REFINE authorizes only the mismatched required axes; DELEGATE authorizes only named delegated axes, preserving everything else. The caller must validate actual changes before representing them as compliant and record acceptance only when the user has accepted.

Example (JSON input, not prose parsing):

~~~json
{
  "axes": ["tone\tdark|light", "detail\tplain|rich"],
  "options": ["original\ttone=light|detail=plain", "darker\ttone=dark|detail=plain"],
  "comparisons": ["tone-test\toriginal\tdarker\tyes"],
  "events": ["e1\tBASELINE\toriginal\t", "e2\tDISSATISFIED\toriginal\t"]
}
~~~

The result begins `STATE\toriginal\topen\tEXPLORE\t` and contains `NEXT\ttone-test\ttone\t188722\t0`. Append SHOW and VOTE events after displaying the real alternatives. A vote for B adds evidence for dark in the plain background but leaves the original untouched. An explicit `REQUIRE` for dark returns REFINE until the caller registers and accepts a matching option.

## Implementation boundary and evaluation

The shared Kotlin module and JS export are the canonical implementation; Python mirrors them. The opt-in CLI and skill can drive the protocol. The existing JS likes/dislikes, lexical preference scoring, association history and synthesis prompt contracts are unchanged. They are whole-output evidence and must not be migrated into axis requirements. Infinite Prompts integration is a separate decision; the engine does not implement app UI, artifact generation, automatic semantic validation, cross-task storage, or user research.

Regression tests cover nondirectional feedback, verified single-axis attribution, confounded and incomplete comparisons, repeated and reversed votes, silence, explicit constraints, reopening, stale responses, background changes, rejection of duplicate IDs and deterministic experiment ranking. Test the hypothesis itself using the four experimental conditions in the essay, independent blinded human assessment, and a record of how many decisions were supported by expressed or delegated intent. The numerical information-gain model is provisional; calibrate or replace it using those experiments rather than claim it measures creativity.
