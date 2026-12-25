---
name: "otherwise"
description: Find unexpected but structurally grounded connections between a problem and a distant domain. Ranks cross-domain "structural gap" pairs from a typed concept graph, using a bundled library of problem archetypes, domain vehicles and shared mechanisms (threshold, feedback loop, buffering, bottleneck and more), optional bundled semantic vectors and word-association remoteness, picks the next pair the way the Infinite Prompts app does (least-used first, steered by votes), and builds synthesis prompts for problem solving, rhetorical reframing, creative writing or image premises. Use whenever the user wants novel analogies, bisociation, lateral thinking, an unexpected angle, a metaphor from another field, a cross-domain comparison ("what is this like elsewhere?", "what could ecology or finance teach us?"), a reframe of a stuck problem, a non-obvious pitch opener, or a fresh story premise, even if they never say "bisociation". Also use its intent planner for vague creative revision requests to discover preferences through controlled comparisons rather than inventing direction.
---

# Otherwise

Built from HereLiesAz/otherwise: the Kotlin engine compiled to a JS ES module, plus the original Infinite Prompts PWA's selection layer. Ranking, validation, remoteness and prompt text come from that runtime and are deterministic and local. The skill returns evidence and instructions; you, Claude, do the synthesis. Nothing here calls a network service or a model.

## Bundle layout

~~~
otherwise/
  SKILL.md
  NOTICE.md                  sources, licenses, redistribution decisions
  LICENSES/                  CC BY 4.0, CC BY-SA 4.0, CC BY-NC-ND 3.0 texts
  engine/index.mjs           re-exports the compiled Kotlin entry (plus its sibling .mjs file)
  src/                       selection.mjs, feedback.mjs (the PWA's selection rule), data.mjs (data lookup)
  bin/rank.mjs               JSON in, ranked pairs out; also --prompt
  bin/select.mjs             pick the next pair the app's way; keep history and votes in files
  bin/swowgraph.mjs          association chain / nearest words (path, near); also builds a graph from SWOW files you supply
  bin/assoc.mjs              remoteness check from a full word-association file you supply (not bundled)
  data/core/                 library.tsv (387 rows), concepts.md, definitions.tsv, lexicon.tsv, swow-words.tsv
  data/idioms/idioms.tsv     4,002 idioms with their three nearest mechanisms (embedding cosine)
  data/norms/norms.tsv       Zipf word frequencies, 38,382 words
  data/vectors/              MiniLM vectors for the library's tensions and vehicles; vectors.json says how they were made
  data/swow/edges.tsv        association graph derived from SWOW-EN18 (CC BY-NC-ND 3.0)
~~~

## Start from the library

Most requests need no hand-built graph. Read `data/core/concepts.md`, then write only the user's own tension row(s), choosing bridges from the taxonomy there. Run with the library merged in and scoped to your tension:

~~~sh
echo '{"rows":["signups\tPROBLEM_TENSION\tvolunteering\tsynchronization|buffering"]}' | node bin/rank.mjs --library --anchors signups
~~~

The bundle carries no research evidence graphs; pass `--no-secondary` to leave the evidence step out.

Or skip the custom row and use an archetype id (e.g. `--anchors surge_then_lull`) when the problem has a recognizable shape. Library vehicles are broad on purpose; add the user's own vehicles as rows when they name a domain. A row you supply replaces a library row with the same id. Without `--anchors`, every library tension is ranked and the output is long.

## Procedure

1. Build the graph rows from the user's material.
   - Row format: exactly four tab-separated fields: `id<TAB>ROLE<TAB>domain<TAB>bridge1|bridge2`. Roles: `PROBLEM_TENSION`, `DOMAIN_VEHICLE`, `MECHANISM_BRIDGE`. Ids are unique.
   - A bridge is an explicit abstract mechanism (e.g. "threshold") that you judge both concepts genuinely share. A shared word is not a bridge. Every bridge named must also exist as its own `MECHANISM_BRIDGE` row (domain and bridges empty); `rank.mjs` adds missing ones itself and lists them on stderr, so check that list for typos.
   - Write tabs as `\t` escapes in JSON; literal tabs make it invalid. Minimal graph:

~~~json
{"rows":["t1\tPROBLEM_TENSION\tsignups\tthreshold",
         "v1\tDOMAIN_VEHICLE\tbiology\tthreshold",
         "threshold\tMECHANISM_BRIDGE\t\t"]}
~~~

2. Optional evidence, each a flag on `rank.mjs`:
   - Bundled MiniLM vectors are on by default for every concept that has one, adding a cosine distance to novelty; `--no-vectors` turns them off. Concepts you add yourself have no vector, so their pairs get no cosine (unknown, not zero). To use your own vectors instead pass `"embeddings":["id<TAB>v1,v2,..."]` from one real encoder; never invent vectors.
   - `--swow`: append `swow_hops` and `swow_cost`, the cheapest chain through the bundled association graph between the two concepts' cue words (cost is the sum of -ln strength, so higher is more remote). Words come from `"words":{"id":"word"}` in the JSON, else `data/core/swow-words.tsv`, else the id itself; give your own tension a plain single word the same way.
   - `--remote-weight W` (try 0.25): add W x remoteness to novelty, where remoteness is that cost scaled 0 to 1 between the 10th and 90th percentile of the tension's candidates. Default 0, which leaves scores unchanged. Pairs with no cost add nothing.
   - SWOW-derived word vectors (`data/swow/word-vectors.tsv`) are on by default: for every pair whose two concepts both have a cue word, the cosine distance comes from them instead of MiniLM; any other pair keeps its MiniLM distance. `--no-word-vectors` turns them off (the pre-word-vector scores). The two measures barely agree (Spearman about 0.12); the word vectors track human word-similarity ratings better than the raw association signals do, but nothing shows they yield better analogies. With `--remote-weight`, SWOW counts once per pair: a pair scored by word vectors gets only the remoteness its path cost shows beyond its vector distance.
   - `--history FILE`: pairs already used (see step 5) count as observed and are penalized. Or pass `"observations":["anchor<TAB>remote"]` directly.
3. Run from the skill directory:

~~~sh
echo '{"rows":[...]}' | node bin/rank.mjs --library --anchors signups --swow
~~~

   Malformed input exits non-zero with a one-line reason that names the offending line; fix the rows and rerun.
4. Output lines: `anchor<TAB>remote<TAB>novelty<TAB>observed<TAB>bridges<TAB>cosine`, plus `swow_hops<TAB>swow_cost` with `--swow`. Take the top pair; among near-ties in novelty, prefer the higher swow_cost, since a real mechanism between associatively distant concepts is the point.
5. Optionally pick the pair the way the app does instead of taking the top line. Only the least-used pairs are candidates; inside that tier the weight is novelty, nudged by votes on earlier premises that used the same concepts; one pick in five is uniform over the tier. Every candidate keeps a chance, so the same top pair is not served every time.

~~~sh
node bin/rank.mjs --library --anchors signups --history h.json < in.json | node bin/select.mjs pick --history h.json --ratings r.json
node bin/select.mjs record --history h.json --core "the premise you wrote" --anchor signups --remote coral_bleaching --bridges "threshold|hysteresis"
node bin/select.mjs vote --ratings r.json --core "the premise you wrote" --vote 1     # -1 dislike, 0 clears
~~~

   History and ratings are plain JSON files in a place the user chooses; the skill keeps nothing between runs on its own. Record a pair only after a premise was actually written from it. Votes are reversible: changing or clearing one removes its influence.
6. Build the synthesis prompt:

~~~sh
node bin/rank.mjs --prompt MODE ANCHOR REMOTE "bridge1|bridge2" [DEVICE] [--norms data/norms/norms.tsv] [--idiom-min 0.4]
~~~

   MODE is `PROBLEM_SOLVING`, `RHETORICAL_REFRAME`, `CREATIVE_WRITING` or `IMAGE_PREMISE`; DEVICE (default chiasmus) applies to reframing. The output is the instruction plus anchor, remote domain and shared mechanisms, then reference blocks (at most four mechanisms): "Mechanism meanings" for every mode; for the three text modes "Lexical material" (WordNet terms and VerbNet verbs; `--norms` puts the most familiar words first, any `word<TAB>number` file works); for creative writing and reframing "Idioms" (IdiomKB, up to four per mechanism at cosine 0.4 or more; matching is by embedding and noisy, so use an idiom only when it truly fits). **Image premises get the meanings only**: their instruction forbids requiring either domain's vocabulary or imagery, so no word lists or idioms are added. Follow the output as written.
7. Optional remoteness check for one pair, by concept id or word:

~~~sh
node bin/swowgraph.mjs path bundled surge_then_lull mast_seeding   # hops, cost, chain of words
node bin/swowgraph.mjs near bundled forest 10
~~~

   Words must be among SWOW's roughly 12,000 cues and their common responses. Only the 20 strongest responses per cue are stored, so "no path" means no path through those edges, not none in the full data. To check against a full SWOW file or rebuild the graph: `node bin/swowgraph.mjs build strength.SWOW-EN.R123.*.csv OUT_DIR --r1 strength.SWOW-EN.R1.*.csv --cues cueStats.SWOW-EN.R123.*.csv --responses responseStats.SWOW-EN.*.csv`, then pass `OUT_DIR` in place of `bundled`. `bin/assoc.mjs FILE WORD1 WORD2 ...` gives direct strength and association-vector cosine from a full strength file.

## Intent discovery for revisions

Use this in addition to analogy ranking when the user wants improvement but has not established the direction. Do not convert "make it better" into a guessed requirement. Keep the accepted artifact unchanged until explicit acceptance. The user can choose, reject both, express no preference, or grant discretion. If the user gives explicit direction, apply only that direction while preserving the rest.

`node bin/intent.mjs` reads one task's JSON object with four arrays of tab-separated rows:

- `axes`: `axis<TAB>value1|value2`; propose meaningful dimensions, not presumed preferences.
- `options`: `artifact_id<TAB>axis=value|axis=value`; describe actual immutable artifacts, leaving unknown values out.
- `comparisons`: `comparison_id<TAB>left_id<TAB>right_id<TAB>yes|no`; `yes` means you verified the actual alternatives differ in only one declared dimension and hold the others constant. If uncertain, use `no`.
- `events`: `event_id<TAB>kind<TAB>target<TAB>value`; append in order, unique IDs. `BASELINE` initializes an artifact; `DISSATISFIED` or `EXPLORE` targets that baseline (empty if none). `REQUIRE` targets an axis and value; `DELEGATE` and `REOPEN` target an axis, empty value. `SHOW` targets a comparison, empty value, only after showing both real alternatives. `VOTE` targets a shown comparison with value `A`, `B`, `TIE`, `NEITHER`, `UNSURE`, or `WITHDRAW`. `ACCEPT` targets the explicitly accepted artifact, empty value. Other unused values are empty. Use ASCII identifiers (letters, digits, underscore, dot, colon, hyphen). Keep the session ledger and artifacts in caller-owned storage; never reuse another task's requirements as defaults.

The result starts with `STATE<TAB>baseline<TAB>open|closed<TAB>action<TAB>mismatched_required_axes`. `REFINE` means change only the named required axes; `HOLD` means preserve; `EXPLORE` means take a `NEXT` comparison (highest expected information first), not a replacement; `DELEGATE` means act only on explicitly delegated axes; `ASK` means obtain a meaningful contrast or ask for direction. `AXIS` rows show requirements/delegation/unknown and epoch; `EVIDENCE` rows show contextual pairwise counts; `OUTCOME` rows show the latest response and attribution status. `NEXT` gives comparison ID, axis, information score and directional observation count. Unknown is not disapproval. A whole-output vote is not permission to change its parts; a controlled vote is evidence, not an instruction. An explicitly reopened axis retires earlier directional evidence without erasing history. Do not repeatedly ask when the user already gave direction or delegated discretion.

Use the normal rank procedure to suggest unfamiliar, structurally grounded possibilities, then verify which dimensions actually changed. Show contrasts as experiments, not improvements. If no comparison can be verified, retain whole-output evidence and ask for a meaningful direction instead of inventing one. Only the caller can record actual user feedback or acceptance. The engine does not infer natural-language intent or generate the alternatives itself.

## Rules

- Novelty is a heuristic, not a probability. A zero co-occurrence count means "not observed in the supplied data", not "unprecedented". Word association measures lay semantic distance, not whether a mechanism is real.
- Validate any proposed mechanism before presenting it as fact.
- Do not call network services or embedding APIs from this skill.
- Licenses differ by dataset (SWOW is CC BY-NC-ND, non-commercial; IdiomKB states no license; norms are CC BY-SA). Read `NOTICE.md` before passing the bundle on.

## Rebuilding

Repo-only. From the root of HereLiesAz/otherwise (JDK 17 or 21): `python3 scripts/build_skill.py` compiles the engine, assembles `build/otherwise/` and writes `otherwise.skill`. `node js/test/cli.test.mjs` is the regression test for the scripts.
