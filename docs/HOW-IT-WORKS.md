# How it works

The engine is a pipeline with four stages. Each is deterministic and local; nothing calls a network service or a model. Source of truth: `kotlin/src/commonMain/kotlin/com/hereliesaz/otherwise/`. JS runs the compiled Kotlin; Python is a port held to it by golden files.

~~~text
rows (typed concepts) ──► graph ──► ranked pairs ──► one chosen pair ──► prompt
                           ▲            ▲                                  ▲
                 SWOW word vectors   SWOW path cost                 meanings, lexicon,
                 or MiniLM vectors   (optional weight)              idioms, norms
~~~

## 1. Concepts and the graph

Input is rows: `id<TAB>ROLE<TAB>domain<TAB>bridge1|bridge2`.

| Role | Meaning |
| --- | --- |
| `PROBLEM_TENSION` | What is stuck. The anchor you rank from. |
| `DOMAIN_VEHICLE` | A field to borrow from. The candidate remote side. |
| `MECHANISM_BRIDGE` | An abstract mechanism (`threshold`, `buffering`, `feedback_loop`). Domain and bridges empty. |

A tension or vehicle lists the mechanisms it is judged to share. Bridges are author judgment, not data. A word shared by two concepts is not a bridge. `BisociativeGraph.linkMechanism` rejects a bridge that is not itself a `MECHANISM_BRIDGE` node.

The bundled library (`data/core/library.tsv`) has 60 tensions, 167 vehicles and 160 mechanisms. Rows you supply replace library rows with the same id. Observed use (past picks) is a separate edge kind, so frequency never counts as a relationship.

## 2. Ranking: structural gaps

`rank` takes each tension and scores every vehicle as a candidate gap. A candidate survives if:

- it is a `DOMAIN_VEHICLE`;
- it shares at least one mechanism with the tension (`requireBridge`);
- the domains differ, when both are known.

Pairs already used are kept but penalized, not dropped. A survivor's novelty is:

~~~text
novelty = 1 / (1 + observed)
        + 0.5 if the domains differ (or, with unknown domains, the observed-use communities differ)
        + 0.5 x semantic distance           (0 when unknown)
        + 0.1 x min(shared bridges, 3)
        + remote_weight x remoteness        (optional)
~~~

- `observed` is how often the pair was used before (`--history`, or `observations`).
- **Semantic distance** is cosine distance in [0, 2]. When both concepts have a SWOW word vector it comes from those; otherwise from the MiniLM embedding; otherwise it is unknown, never zero. Unknown contributes nothing.
- **Remoteness** (only with `--remote-weight W`, default 0) is the cheapest SWOW association chain between the two cue words. Cost is the sum of `-ln(strength)` along the chain, so higher is more remote. It is scaled 0 to 1 between the 10th and 90th percentile of that tension's candidates (lowest to highest when there are ten or fewer). A concept with no cue word is looked up by its id. A pair whose distance already came from word vectors gets only the remoteness its path cost shows beyond the vector distance, so SWOW counts once; with fewer than two such candidates that excess cannot be measured and nothing adds. Pairs with no recorded cost add nothing.
- Output is sorted by novelty, ties by id. Novelty is a heuristic, not a probability. A zero count means not observed in the supplied data, not unprecedented.

Output columns: `anchor remote novelty observed bridges cosine`, plus the raw association cost with the library API, or `swow_hops swow_cost` from the CLIs with `--swow`.

## 3. Selection

Taking the top line always serves the same pair. `select pick` (JS, `selectAssociation`) instead:

1. Keeps only the least-used pairs (minimum `observed`).
2. With probability 0.2, picks uniformly from that tier.
3. Otherwise picks with weight `max(0.05, novelty) x (1 + 0.5 x affinity + 0.2 x lexical)`. Affinity is the mean of per-concept vote averages (votes on earlier premises that used the concept, shrunk by `count + 2`). Lexical is a preference score from the words of rated premises (`js/src/feedback.mjs`).

Every candidate keeps a positive chance. History (one record per premise, at most 1,000) and votes (`1`, `-1`, `0` clears) are JSON files you choose. Votes are reversible; clearing one retracts its influence. Record a pair only after a premise was written from it. This layer is the original Infinite Prompts PWA's selection and feedback code. There is no second JS graph algorithm.

## 4. Prompts

`SynthesisMode` selects one instruction. The prompt is that instruction, then `Anchor`, `Remote domain`, `Shared mechanisms`, then reference blocks.

| Mode | Instruction asks for | Blocks |
| --- | --- | --- |
| `PROBLEM_SOLVING` | three causal principles from the remote domain, mapped onto the problem, two interventions | meanings, lexical |
| `RHETORICAL_REFRAME` | three sentences: vehicle, pivot to the thesis, closing device (default chiasmus) | meanings, lexical, idioms |
| `CREATIVE_WRITING` | the anchor conveyed indirectly through the remote domain's mechanics, with subtext | meanings, lexical, idioms |
| `IMAGE_PREMISE` | one specific, unresolved, visually underdetermined premise using the mechanism as a hidden connection | meanings only |

Blocks cover at most four mechanisms. **Meanings** are one-line definitions (`definitions.tsv`). **Lexical** is WordNet terms and VerbNet verbs per mechanism, most familiar first when norms are supplied. **Idioms** are IdiomKB entries whose MiniLM cosine to a mechanism is at least 0.4 (matching is by embedding and noisy). Image premises get meanings only, because their instruction forbids requiring either domain's vocabulary or imagery.

The prompt is for you to send. You or your model does the synthesis and must validate any proposed mechanism before presenting it as fact.

## Data and why SWOW is its own directory

`data/` has five directories: `core/` (authored library, definitions, cue-word map, lexicon), `norms/` (wordfreq), `idioms/` (IdiomKB), `vectors/` (MiniLM embeddings of concept ids) and `swow/` (association graph and derived word vectors). The code never needs the bundle to be one package; it needs a folder with those five directories, found through `OTHERWISE_DATA`, an installed data package, or the repository checkout.

`swow/` is separate on disk because its license differs from everything else: SWOW-EN18 is CC BY-NC-ND 3.0, non-commercial. Keeping it in one directory with its own license text makes it removable and attributable. Earlier releases also shipped it as a separate package (`-swow`); 0.2.1 folded that into the single data package, so the package license is mixed. Deleting `data/swow/` leaves a working engine in which remoteness and word vectors report unknown. Terms and decisions: [NOTICE.md](../NOTICE.md), [DATASETS.md](DATASETS.md). Word-vector method and results: [WORD-VECTORS.md](WORD-VECTORS.md).

## One implementation, three runtimes

- Kotlin is the reference. JS is its compiled output (`js/engine/`, generated, not committed).
- Python is a port. `tests/fixtures/*-golden.*` pin library ranking (to 1e-9), SWOW paths, word-vector cosines and prompt text; Kotlin, Python and the JS CLI must all match.
- The skill and `.azp` bundle the compiled engine, the CLI scripts and `data/`.

## Intent discovery (optional)

The pipeline above discovers possibilities; it does not establish whether a person wants them. The separate task-local intent graph replays explicit requirements, delegation, acceptance, dissatisfaction and comparison outcomes. It preserves the baseline until acceptance and ranks controlled experiments by expected information gain. It does not change novelty scores, infer direction from vague criticism, or attribute a whole-output vote to every feature. See [INTENT-DISCOVERY.md](INTENT-DISCOVERY.md) for the design, update rules and API, and [AI-SLOP-42-AND-THE-MONTY-HALL-PARADOX.md](AI-SLOP-42-AND-THE-MONTY-HALL-PARADOX.md) for the hypothesis.
