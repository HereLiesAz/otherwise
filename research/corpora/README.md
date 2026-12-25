# Cross-domain research corpora

This is the first source-backed research collection for otherwise. It is not the runtime concept library, a replacement for SWOW, or a reproduction of CrossBee's learning algorithm. Nothing in these files is automatically loaded by the engine.

## Why collect by field?

A corpus of papers about magnesium is not a corpus of chemistry. A large collection of novels is not a representative corpus of art. Collect by discipline, then by subdiscipline. Preserve the original source classification and the document identifier so that every relationship can be investigated.

The `scholarly-fields.tsv` and `scholarly-topics.tsv` files contain the OpenAlex hierarchy (4 scholarly domains, 26 fields, 252 subfields and 4,516 topics). They include medicine, biology, chemistry, physics and astronomy, earth sciences, engineering, mathematics, computer science, business and humanities. `scholarly-vocabulary.tsv` lists the keywords published for those topics, grouped by their original field and subfield. These are taxonomy entries, not observed document frequencies. They must not be mixed with the document-derived statistics.

The title corpora use source-specific leaf IDs. `domain-hierarchy.tsv` maps each source label to sector, field, subfield and record kind; it is an explicit editorial grouping, not an assertion that source labels are equivalent to OpenAlex IDs. In particular CrossBee's magnesium and migraine sets are retained as a benchmark, not treated as representative samples of chemistry and medicine. The arXiv primary-category sample includes quantum physics, high energy physics, relativity, nuclear physics, machine learning and other computer science categories. The materials collection includes electrochemistry, thermodynamics, polymers, semiconductors and related material subfields. Broad paper collections for medicine, biology, astronomy, chemistry and the other under-covered scientific fields still need to be acquired. The taxonomy and source register expose those gaps instead of inventing coverage.

## The arts are not literature

Use separate collections for literature (fiction, poetry, drama, essays), visual art, architecture and design, craft and textiles, music, film, photography, dance and other performance, and interactive media. Maintain separate fields for primary works and for research or criticism about those works. A painting's title is not the painting; a track title is not its sound. For nontextual work, collect catalog terminology, work descriptions, techniques, materials, instrumentation, movement notation, and structured features where their licences allow. Use those alongside, not as substitutes for, actual works or validated observations about them.

Do not merge literary text with all other arts just because it is easier to tokenize. Sample within each subfield, average the subfield rates within a field, and weight fields equally at comparison time. Do not give a novel more votes because it has more words. For longer texts, count a term at most once per document (or one fixed-size, documented segment if the record unit differs); keep the record kind visible and compare like with like. The current index excludes archive/library catalog records and the biomedical benchmark. It contains no primary literature texts. When literature is added it should contribute as one field, not as an arbitrarily large denominator for the arts.

## Collected data

The manifest records exact upstream repository revisions, file hashes, sampling caps, exclusions, source labels and counts. These title collections were extracted from real source records; they are not AI-written example titles.

| File | Content |
|---|---|
| `science-titles.tsv` | CrossBee-style magnesium/migraine benchmark reproduction |
| `materials-science-titles.tsv` | Materials research titles, by upstream gold cluster |
| `arxiv-titles.tsv` | Physics, computing and statistics titles, by primary arXiv category |
| `creative-titles.tsv` | Art Institute of Chicago catalog titles, by department |
| `music-titles.tsv` | MTG-Jamendo track titles with one source genre tag |
| `film-titles.tsv` | Genre2Movies movie titles with one source genre |
| `business-titles.tsv` | NBER working-paper titles associated with exactly one research program |
| `scholarly-fields.tsv` | OpenAlex field and subfield hierarchy |
| `scholarly-topics.tsv` | OpenAlex topic labels and keywords |
| `scholarly-vocabulary.tsv` | Keyword occurrences across source topics, by scholarly subfield |
| `scholarly-coverage.tsv` | Number of taxonomy topics per OpenAlex subfield (not paper counts) |
| `domain-hierarchy.tsv` | Source-domain to sector/field/subfield mapping |
| `corpus-coverage.tsv` | Actual collected document coverage, by research field |
| `cross-domain-terms.tsv` | Shared term/phrase document frequencies by source label |
| `cross-sector-terms.tsv` | Shared terms/phrases spanning science, arts or business |
| `cross-field-terms.tsv` | Shared terms/phrases with equal-subfield and equal-field rate estimates |

Title files have no header: document ID, source-domain ID, title. Other TSV files have headers. All files are UTF-8. IDs preserve DOI, arXiv ID, museum or track ID where available; Genre2Movies uses its source title/year key and the CrossBee reproduction uses its original corpus-local IDs. Source URLs are in `manifest.json`. The bibliography titles and source tags are not evidence that a mechanism exists.

## Method and limits

The corpus is a capped deterministic sample of the available source records (FNV-1a of the source-prefixed ID); caps differ by source because availability and record type differ. No artificial equality of raw document counts is claimed. OpenAlex keywords are copied as vocabulary, not treated as sampled works. The sample is English-oriented; it contains multilingual titles and the tokenizer is not language-specific. There is no guarantee of unique works across different sources or editions. Single-category restrictions introduce selection bias and remove interdisciplinary examples; use them for the initial comparison collections, and preserve multi-label works in a separate future validation set.

The term index tokenizes normalized titles, counts each distinct contiguous one-to-three-word term once per record, and removes short words and a documented English stopword list. A candidate needs support from at least two documents in at least two source subfields. Rates are document frequency / number of documents in that source subfield. The field-balanced index averages those rates over all sampled subfields within a field, including zero rates, and averages over qualifying fields equally. It lists the qualifying raw counts as well. This prevents a large collection from contributing proportionally more evidence by size, though the candidate threshold and source availability still affect which terms appear. Scores are descriptive, not probabilities, causal links or CrossBee's original score. Common terms and coincidental homonyms remain possible.

Next, collect source-licensed abstracts and descriptions by scientific field and subfield, not just titles; store source identifiers, source classification, date, record kind, text licence and query/snapshot details. Use the `collect_openalex.py` command for a title-only, stratified sample; abstract and full-text acquisition requires separately confirmed rights. Validate candidate bridges against the original records and actual shared mechanisms before adding any to the otherwise concept library.

## Acquiring the missing science collections

With an OpenAlex key supplied in the `OPENALEX_API_KEY` environment variable, run from the repository root:

~~~sh
python3 research/corpora/collect_openalex.py --field 11 --field 13 --field 16 --field 27 --field 31 --per-subfield 100 --output /path/to/new-science-collection
~~~

These numeric source field IDs select agricultural and biological sciences, biochemistry/genetics/molecular biology, chemistry, medicine, and physics/astronomy. Repeat `--field` for additional fields (see the hierarchy file). The command writes bibliographic titles and provenance as JSONL, plus a per-subfield collection manifest. It refuses to overwrite an existing collection and records an incomplete status if acquisition stops. It does not fetch abstracts, spend API credits automatically, or append results to the engine. The live OpenAlex index changes; the fixed seed makes the sampling procedure repeatable, not a guarantee of identical results across snapshots. The current environment could not reach the live API, so the broader paper collection is pending; the checked-in title samples were acquired through the source snapshots in the manifest.

## Source register and rights

See [SOURCES.md](SOURCES.md). These corpora live under `research/`, not bundled `data/`, so the additional source corpora are not part of the runtime; only the graphs and vectors derived from them ship, as `evidence/` in the data packages. Retain source rights and attribution. Do not use the noncommercial datasets or their combined derived indexes for commercial purposes. Do not assume that an open repository licence grants rights to underlying third-party documents or media.

## Secondary evidence lookup

Run `python3 research/corpora/query_secondary.py resonance feedback` for the shared-term index (exact normalized phrases, separate field groups, original frequency evidence, per-field cap). It never modifies primary ranks or asserts a mechanism.

The Python engine reads the materialized graphs directly and still leaves primary ranks alone:

~~~sh
python3 -m otherwise secondary research/corpora/derived "quantum" --limit 3
python3 -m otherwise secondary research/corpora/derived "wave" "echo" --bridge
python3 -m otherwise rank --library --anchors surge_then_lull
python3 -m otherwise rank --library --anchors surge_then_lull --no-secondary
python3 -m otherwise rank --library --anchors surge_then_lull --secondary research/corpora/derived --secondary-json evidence.json
~~~

`rank` returns evidence by default: after the ranked rows come a `#evidence` line and one JSON object per ranked pair (observed document frequency, strongest context terms, most similar terms, and context shared by the two ends of a pair). The ranked rows are byte-identical to a run with `--no-secondary`. `--secondary DIR` reads another directory instead of the bundled graphs, and `--secondary-json FILE` also writes the evidence to a file. Evidence is grouped by field, each source in its own context space, with `record_kind` (title or full text) kept visible, and every field gets the same quota whatever its size. The graphs ship in the data packages as `evidence/` (built from `research/corpora/derived`, no source text), and the Python and JavaScript CLIs find them with no flag; the Kotlin engine does not read them yet.

## Additional science journal collections

`scienceverse-titles.tsv` contains DOI-deduplicated bibliographic titles from the pinned [scienceverse/papers](https://github.com/scienceverse/papers/tree/16a68d13502d0127533b429e1935dc8ce7b4acbd) collection. `scienceverse-provenance.tsv` preserves per-record publication year and upstream licence label; `scienceverse-hierarchy.tsv` maps journal collections to fields and subfields, and `scienceverse-manifest.json` records source blob IDs and counts. Journal scope is not an article-level classification. Only titles are included; use DOI records for attribution and verify article-specific rights before obtaining full text. These collections are not yet included in the existing cross-field index; do not interpret the old index as covering them.

## Archived web text (local research)

`archive_collect.py` streams Common Crawl WET files from local storage or explicit `https://data.commoncrawl.org/` URLs. `archive-sources.tsv` is an initial editorial host/path registry, not a validated corpus or a claim of coverage. Inspect and refine classifications before acquisition. For example:

~~~sh
python3 research/corpora/archive_collect.py /path/to/capture.warc.wet.gz --output /path/to/new-archive-corpus
~~~

The output directory contains full text with capture provenance, a registry digest, an acquisition manifest and an independent cross-field term index. Exact normalized duplicate text is counted once; near duplicates and URL-history consolidation are not yet implemented. Source quotas and site/subfield averaging limit size bias. The current collector requires English language metadata and does not extract HTML or remove boilerplate beyond the WET conversion. Keep output outside version control: archived material is not automatically licensed for redistribution. Review source rights before publishing either text or derived evidence. Targeted Wayback replay is implemented in `wayback_collect.py` (see below). No live Common Crawl run has been acquired yet.

## Project Gutenberg acquisition

`gutenberg_collect.py` reads the public Gutenberg catalog (`pg_catalog.csv`), classifies English texts by Library of Congress class into the registry's names (QA mathematics, QB and QC physics, QD chemistry, QE earth_science, QH426 genetics, other Q biology, T engineering, TT and TX diy, BC logic, B philosophy, P linguistics, J politics, HB and HC economics, M music), keeps a hash-ordered sample of `--quota` books per subfield, strips the licence header and footer, and streams the opening 400,000 characters of each through `corpus_graph`. No book text is written. Books outside those classes, such as literature, are skipped. A book with no plain-text edition is recorded as a failure.

~~~
python3 research/corpora/gutenberg_collect.py mathematics --quota 100 --output /path/to/gutenberg-graph
~~~

The topic is a sector, field or subfield. `--shard I/N` partitions books disjointly by hash, so `SCRIPT=research/corpora/gutenberg_collect.py` with `SHARDED=true` works in the pipeline and merges exactly like the other crawlers.

## Patent acquisition

`patents_collect.py` reads patent text by three independent routes, all into `invention/patents`, with the CPC section letter as the subfield (for example `cpc_g_physics_and_computing`). Only counts, graphs, vectors and per-patent provenance are written.

- `--route hupd`: the Harvard USPTO Patent Dataset on Hugging Face, applications filed 2004 to 2018. Keyless. Each year is one archive of several gigabytes, but only the first `--quota` records are read before the stream is closed. Live-checked.
- `--route google`: Google Patents public search for `--query` terms (repeatable). Recent patents, keyless, but an undocumented endpoint: it answered 503 for some pages in a live check, and each such page is recorded as a failure. Use a larger `--delay` for bigger runs.
- `--route odp`: the USPTO Open Data Portal bulk full-text product (`--product`, default `PTGRXML`; the newest `--files` files). Needs a free key in the `USPTO_ODP_API_KEY` environment variable (a GitLab CI variable on the runners); without one it stops with a message. Written against the published product listing and covered by mocked tests only, not yet run against the live service.

~~~
python3 research/corpora/patents_collect.py patents --route hupd --years 2016-2018 --quota 200 --output /path/to/patent-graph
~~~

Work units (years, queries, files) are partitioned disjointly by `--shard I/N`, so the routes run in the pipeline like the other collectors.

## Idea-community acquisition

`ideas_collect.py` reads places where people look for the next idea, filed under the registry's `invention` sector. Short items (a blurb, a title, a post) are grouped into documents of `--batch` items, so each document is long enough for graph statistics. Only counts, graphs, vectors and per-document provenance are written.

- `--route kickstarter`: the newest Web Robots Kickstarter dump (`crowdfunding`, one subfield per Kickstarter category); `--items` caps the project lines read. Live-checked.
- `--route hackernews`: stories from the Algolia API per `--query` term (`startups`). Live-checked.
- `--route reddit`: posts from the Arctic Shift public archive API per `--subreddit` (DIY, hacking, startups, foss and emerging_tech communities, mapped in `SUBREDDITS`). No Reddit login and no scraping; Reddit's own endpoints answer 403 from here. Live-checked.
- `--route rss`: feeds given as `--feed FIELD=URL`. Live-checked with a maker feed.
- `--route stackexchange`: questions from an extracted Stack Exchange `Posts.xml` (`--posts`); the archive.org dump is a 7z file, which the runner must unpack first. Parser covered by tests only.

~~~
python3 research/corpora/ideas_collect.py invention --route reddit --subreddit DIY --pages 5 --output /path/to/ideas-graph
~~~

Work units (dump, query, subreddit, feed) are split disjointly by `--shard I/N`.

## Keeping a finished crawl

GitLab artifacts expire after seven days. To keep a run, use Actions > Save GitLab graphs > Run workflow on GitHub with the GitLab pipeline id and a directory name (for example `commoncrawl-2026-12`). The workflow downloads the pipeline's `merge` job artifact (the GitLab project is public, so no login is needed to read it), checks it with `ci/save_graphs.py`, and opens a draft pull request adding it under `research/corpora/derived/NAME`. `save_graphs.py` accepts only per-field `nodes.tsv`, `edges.tsv` and `vectors.jsonl` plus `graph-manifest.json` and `provenance.jsonl`, refuses any other file, any file over 50 MiB and an existing destination, so source text cannot be committed. The evidence search finds new directories on its own, because it globs every `nodes.tsv` under `derived`. Runs started by the workflow do not start other workflows, so run a PR's checks by hand if you need them.

## Wayback acquisition

`wayback_collect.py` discovers captures for a registered sector, field or subfield through the Internet Archive CDX server (successful HTML only, one row per content digest), samples them evenly across capture years, replays each unmodified (`id_`), extracts visible text, translates anything not tagged English, and streams it through the archive collector into `corpus_graph.write_graph`. No page text is written.

~~~sh
python3 research/corpora/wayback_collect.py physics --per-source 20 --from 2005 --output /path/to/wayback-graph
~~~

`--from` defaults to 2018: CDX answers oldest-first and sampling keeps only `https` originals, so without a lower bound the first 500 rows of a large site are 1990s `http` captures and the source comes back empty. Pass `--from 1996` to override. CDX `original` records how a page was crawled, not what the site serves, so `http://host[:80]/` captures count as their `https` equivalent for keying and sampling (`archived_key`); replay still fetches the stored original unchanged. Other ports, userinfo and other schemes are refused.

`--cdx-limit N` sets how many CDX rows per source are fetched before sampling (default 500, up to 10,000); `--per-source` then samples evenly across capture years. The registry (`archive-sources.tsv`) now lists 126 sources across science, creative, business, humanities (philosophy, logic, linguistics), society (politics, current_events) and invention (diy, hacking, startups, emerging_tech, foss, crowdfunding: where new ideas surface); since only graphs and vectors are kept and no page text is stored, new sources are added without a rights gate. Refused or timed-out connections are retried four times with doubling backoff (5 s, 10 s, 20 s, 40 s).

Pages whose `lang` is missing or not `en` are never trusted: the language is detected from the text (`langdetect`) and, unless English, translated to English offline with the open Argos Translate models (`translate_en.py`, run directly through CTranslate2, no torch). Translated text feeds term counting only and is never stored; the record id gains a `:translated-XX` suffix. Dependencies are installed lazily and pinned into a temporary directory; models come from `argos-net.com` over HTTPS, at most four languages per run, and each model's SHA-256 is recorded under `translation` in `manifest.json`. Machine translation of small samples is noisy; treat translated-page evidence as lower quality than native English. `--no-translate` restores the old behavior (drop untagged pages). The first use of a language downloads a model of roughly 300 MB.

Requests are rate limited (at least one second) and honor `Retry-After`; redirects are followed only inside `web.archive.org/web/`. Blocked or excluded captures are recorded as failures in `manifest.json` and not retried another way. Replay does not consult the original site's robots.txt. The module is covered by offline tests; the build container cannot reach archive.org, so live runs go through the GitLab pipeline below.

### Diagnosing empty sources

A source can return no captures (`sources_without_captures` in the run's stages). `cdx_probe.py` runs the collector's CDX query and five variants (no collapse, status filter only, one-year window, whole domain, unfiltered) for each scope and writes only counts, errors and timings to `probe.json`. Run it on GitLab: `SCRIPT=research/corpora/cdx_probe.py`, `ARGUMENTS_JSON=[]` (default scopes) or `["--scope","nasa.gov/"]`. Read the job log.

## GitLab acquisition pipeline

The source lives on GitHub, where everything deploys from; crawlers run on GitLab. The GitLab project `hereliesaz/otherwise` mirrors GitHub main, and its own pipeline (`.gitlab-ci.yml`) runs the crawlers, so nothing is edited on GitLab and no second repository, token or cross-repository checkout is involved. A change reaches GitLab only after it is merged to GitHub main; `.github/workflows/gitlab-handoff.yml` then fast-forwards GitLab main to it (never forced; a rejected push means GitLab holds commits GitHub lacks and needs a person). It needs one repository secret, `GITLAB_TOKEN`: a GitLab project access token for `hereliesaz/otherwise` with the Maintainer role and the `write_repository` scope. Start a pipeline by hand (Build > Pipelines > New pipeline) or through the pipelines API, setting `SCRIPT` (a Python file under `research/`), `ARGUMENTS_JSON` (a JSON array of strings) and optionally `TIMEOUT_MINUTES`. The script runs from the pipeline's own commit through `ci/run_acquisition.py`: no shell, a scrubbed environment (no job token), a hard timeout, and only `.tsv`, `.json` and `.jsonl` output up to 50 MiB, kept as a seven-day artifact. Nothing is committed or published automatically. Graph and vector generation runs there too: start a pipeline with `BUILD_GRAPHS=true` and the `graphs` job runs `build_derived.py`, which regenerates `business`, `creative`, `music`, `materials`, `crossbee` and `scienceverse` (byte-identical to the committed `derived/` copies, checked) and re-fetches the pinned STM full texts into `stm`. The `arxiv` and `film` graphs came from a connector-side method that is not reproduced and stay as committed. The artifact is a seven-day `graphs-output/`; to update `derived/`, copy it into a GitHub pull request, since GitHub holds the source. Manifests record the pipeline commit as `source_revision`.

### Sharded, concurrent runs

Set `SHARDED=true` with a script that accepts `--shard I/N` (`wayback_collect.py` does) and the pipeline starts eight `acquire_sharded` jobs at once, then one `merge` job. `shard.py` gives each unit of work, here a registered source keyed `host+path`, to exactly one shard by hashing the key, so no source is fetched twice, none is skipped, and the split does not depend on input order. A shard writes only `counts.jsonl` (per field and group: document count and node and edge document frequencies), `provenance.jsonl` and `shard.json`, never text and never a partial graph. `merge_shards.py` sums the counts and applies `min_df`, group balancing and PPMI once, so the merged `merged-output/` equals a single unsharded run over the same documents (covered by a test that compares `nodes.tsv`, `edges.tsv` and `vectors.jsonl` byte for byte). It refuses an incomplete shard set (unless `--allow-partial`), shards that overlap by source or capture, or shards built from different registries or parameters. Identical text found in two shards cannot be subtracted after counting, so it is flagged in `provenance.jsonl` (`duplicate_of_shard`) and totalled as `cross_shard_duplicates` in `graph-manifest.json`; keying shards by source keeps that near zero. An empty shard is valid. Eight shards at the default two-second delay make about four requests a second against archive.org from eight runners, which is the load to reason about before raising shard counts or lowering `--delay`. A running crawl is never cancelled by a newer commit or pipeline (`workflow:auto_cancel` is `none`, no job is interruptible), so merging to main while crawls run is safe. Per-shard output is still capped at 50 MiB, so lower `--per-source` if a shard fails the size check. The `merge` job allows up to 95 MiB (`--max-mib`, ceiling 95 because GitLab.com artifacts stop at 100 MB), since the merged graph, vectors and provenance are larger than any one shard.

### Common Crawl on the same framework

`archive_collect.py --crawl CC-MAIN-2024-10 --files 40 --shard I/N` lists the crawl's `wet.paths.gz`, keeps a deterministic sample of `--files` WET files (ordered by the SHA-256 of each path, so the sample is reproducible and spread across the crawl), and gives shard I of N its disjoint share by file path. The same script without `--shard` writes a graph directly; with it, it writes counts for `merge_shards.py`. A WET file that cannot be fetched or parsed is recorded under `failures` in `manifest.json` and the rest still count; explicit local or URL inputs that are malformed still fail the run. `--quota` caps documents per registered source per shard, so a source can contribute up to quota times the shard count in total. A live check (8 files, 2 shards, merged) took seconds per file, found 197 registry-matching documents, and flagged one cross-shard duplicate. Output size is the limit: about 4 to 8 MB of counts per WET file at the default quota, against the 50 MiB per-shard cap, so keep to roughly five files per shard (`--files 40` across eight shards) or lower `--quota`. Merge it with `MERGE_MIN_DF=5`: measured on `CC-MAIN-2024-10` with 40 files, the merged graph is 128.7 MB at `min_df` 2, 76.4 MB at 3, 71.6 MB at 4, 24.4 MB at 5 and 11.7 MB at 8, and pairs seen in only two or three full-text pages are mostly noise. Start it on GitLab with `SCRIPT=research/corpora/archive_collect.py`, `SHARDED=true` and `ARGUMENTS_JSON='["--crawl","CC-MAIN-2024-10","--files","40"]'`.

Pushes and merge requests run the `ci/` and `research/corpora/` tests. The GitHub workflow below is legacy and is to be retired once a live GitLab run succeeds; do not start new crawls there.

~~~sh
curl --request POST --header "PRIVATE-TOKEN: $TOKEN" --header "Content-Type: application/json" --data '{"ref":"main","variables":[{"key":"SCRIPT","value":"research/corpora/wayback_collect.py"},{"key":"ARGUMENTS_JSON","value":"[\"science\",\"--per-source\",\"10\"]"}]}' https://gitlab.com/api/v4/projects/89987817/pipeline
~~~

## Central acquisition workflow (legacy)

Acquisition ran on a network-enabled runner through `research-corpus-acquisition.yml` in HereLiesAz/workflows (dispatch from that repository). It checks out a public HereLiesAz repository at an exact SHA, runs one Python script under `research/` with a JSON array of string arguments (no shell, no tokens, hard timeout), supplies `--output` itself, and uploads only `.tsv`, `.json` and `.jsonl` files as a seven-day artifact. Raw pages or media fail the run. Example:

~~~sh
gh workflow run research-corpus-acquisition.yml --repo HereLiesAz/workflows -f target_repository=HereLiesAz/otherwise -f target_repository_id=ID -f target_sha=SHA -f script=research/corpora/wayback_collect.py -f arguments_json='["physics","--per-source","20"]'
~~~

## Topic-focused live acquisition

Run `python3 research/corpora/topic_crawl.py physics --keyword quantum --budget 100 --output /path/to/new-corpus`. Use any registered sector, field or subfield; omit keywords for source-scoped sampling. The crawler discovers same-topic links within the registered host/path scope, observes robots.txt and crawl delays, bounds requests and response size, extracts visible English HTML text, and uses the archive collector's document schema, exact-text deduplication, source quotas and independent field-balanced index. Redirects are not followed automatically. Acquisition is local research only; review rights before redistribution. The initial crawler does not yet use sitemaps, incremental checkpoints, near-duplicate detection or automatic search discovery. It is not run by the primary engine.

## Graph-only acquisition and corpus conversion

Live and WET acquisition now pass each accepted document directly to `corpus_graph.write_graph`; no new raw-text file is written. Outputs are per-field nodes, local-context edges, sparse L2-normalized positive-PMI context vectors, document provenance and graph manifest. These are distributional context vectors, not neural embeddings; no causal relationship is asserted. Site/subfield rates are averaged independently. The graph-only outputs supersede the older text-output descriptions above. The raw STM samples have been removed: `stm_fulltext.py` re-fetches the 110 pinned articles and streams them into `derived/stm`, keeping no text.

Convert each existing title collection independently with `python3 research/corpora/corpus_graph.py research/corpora/arxiv-titles.tsv --hierarchy research/corpora/domain-hierarchy.tsv --output /path/to/arxiv-graph`. Use `scienceverse-hierarchy.tsv` for Scienceverse titles. Taxonomy keywords are not document frequencies and must not be silently mixed into title graphs. No primary graph changes; each output field has its own context space.

All existing collections are materialized under `derived/`: `arxiv`, `film`, `business`, `creative`, `music`, `materials`, `crossbee`, `scienceverse` (titles) and `stm` (full text, 110 articles, 11 per discipline). Each directory holds `graph-manifest.json`, `provenance.jsonl` and one directory per field with `nodes.tsv`, `edges.tsv` and `vectors.jsonl`. Exact duplicate titles are collapsed, so counts can be a little below the title files. `crossbee` (a benchmark topic, not a field) and `creative--archives_and_libraries` (catalogue records) are kept for inspection but excluded from retrieval, as they are from the field-balanced index. The same field can appear in several collections (for example `science--medicine` from both Scienceverse titles and STM full text); those are separate context spaces and are never merged or compared by coordinate.

Regenerate the full-text graphs with `python3 research/corpora/stm_fulltext.py --output /path/to/stm-graph`. Upstream is pinned by commit and its README states the articles are CC BY.

## Merging across sources

Source graphs under `derived/` are never averaged, rewritten or touched. `merge_derived.py` reads them only and builds new vector files in a new directory; it never reads text, because none exists in its path. It has two modes.

`--mode vectors` (the default) builds one vector per term per field (`science--physics` and so on). A term's vector is the sum of that term's own unit vector from each source's `vectors.jsonl` for the field, equally weighted (`--weighting documents` weights by that source's document count for the field), then L2-renormalized. Nothing is recomputed from edges: no PPMI, no rate averaging, no `nodes.tsv` or `edges.tsv`. Each field directory holds `vectors.jsonl` (`{"term", "context"}` per line) and `vector-sources.jsonl`, one audit line per term listing the sources that contributed with their weight, whether the source vector was non-empty (`norm_in_source`) and its context size. `vector-manifest.json` records the sources with the sha256 of each source manifest, per-field counts (terms, non-empty vectors, terms in one source and in two or more), contributing fields, `raw_text_retained` false and the limits. `--global DIR` writes one vector per term across fields: the sum of that term's per-field vectors, equally weighted per field containing the term (`--weighting documents` weights by the field's document count), renormalized, with an audit file of contributing fields and weights. `benchmark--*` fields (`crossbee`) are left out of the global vectors unless `--global-include-benchmark` is given.

~~~
python3 research/corpora/merge_derived.py --derived research/corpora/derived --output /path/to/merged --global /path/to/merged-global
~~~

`--mode graph` is the earlier behaviour, kept so the two can be compared: it sums document frequencies, averages rates over contributing sources, recomputes PPMI and vectors with `--min-df`, and writes `nodes.tsv`, `edges.tsv`, `vectors.jsonl` and `graph-manifest.json` per field (and for `--global`, one graph across fields).

Runs listed in `derived-superseded.txt` are skipped unless named with `--include`. The data packages and the Python and JS `SecondaryGraph` apply the same list, so a superseded run is never loaded beside its replacement. The output directories must not exist; `merged-sources.json` records the sha256 of every source manifest. Limits, also written to the manifests: each source applied its own `min_df`, so a term a source dropped contributes nothing from it (and in graph mode a term below it in every source but above it in the sum is absent); a page captured by two sources counts twice; a summed vector blends source contexts once, at the end; a global vector blends a term's senses across fields, so the per-field vectors remain the sense-specific ones. `crossbee` merges under its own key, `benchmark--crossbee`; leave it out downstream of retrieval.

`compare_vectors.py A B --output NEWDIR` compares two vector sets (merge outputs, a `derived/<run>` directory, or a `--global` directory): per field, term counts and Jaccard, the cosine distribution over shared terms, top-k neighbour overlap, terms only in one side, and with `--sources DERIVED_DIR` the cosine from each merged vector to its source vectors. It writes `report.json` and `report.md`.

## Wikipedia, Crossref, DOAJ and Europe PMC collectors

These collectors live in the crawler repository, `azcamehere/otherwise-crawler` (`research/corpora/`), and run on its Actions (workflow Acquire); GitLab is out of compute minutes. This repository keeps the derived graphs and vectors. Collectors keep everything they find; filter noise afterward on the graphs.

- Title-only, no text: `wikipedia_collect.py`, `crossref_collect.py` (Crossref has no subject filter and its `subject` field is empty, so samples are relevance-ranked and about half off-topic in a physics check) and `doaj_collect.py` (language is the code `EN`, newest first, 50 per page, since the oldest records lack DOIs).
- Text used in memory, graphs only: `wikipedia_fulltext.py`, `doaj_fulltext.py` (abstract plus the full-text page where fetchable, falling back to the abstract) and `europepmc_fulltext.py` (CC-licensed open-access full text). No article text is written.

Save a finished run here with the crawler repository's Save graphs workflow. The runner accepts at most 64 arguments, so split long `--scope` lists for `cdx_rows.py` into batches of 30.

## Filtering afterward

Collectors keep everything and source graphs under `derived/` are never edited. Noise is removed afterwards by `filter_terms.py`, which reads graphs or vectors and writes a new filtered copy plus an audit trail.

~~~
python3 research/corpora/filter_terms.py --derived research/corpora/derived --output /path/to/filtered
python3 research/corpora/filter_terms.py --merged /path/to/merged --output /path/to/filtered-merged
~~~

`--derived` selects runs like `merge_derived.py` (`--include`, `derived-superseded.txt`) and writes `OUT/<run>/<field>/` with filtered `nodes.tsv`, `edges.tsv` and `vectors.jsonl` and an updated `graph-manifest.json`. `--merged` filters a `merge_derived.py` output using its `vector-sources.jsonl` audit trail.

The main mechanism is data-driven boilerplate detection, not a word list. A term is flagged when it appears in at least `--min-runs` (B, default 3) source runs and `--min-sectors` (S, default 3) sectors; is in the top decile (`--web-decile`, default 0.9, the share of that field's terms with a strictly lower balanced rate) of some field in at least `--min-web-runs` (W, default 2) web runs (see "Which runs are web"); those top-decile web fields span at least `--min-web-sectors` (WS, default 3) distinct sectors; and, in the reference runs, it is absent or below `--scholarly-max` (P, default 0.8). Reference runs are every selected run not classified as web (`--scholarly-run NAME`, repeatable, forces runs to be the reference set). Sector breadth is the key discriminator: site furniture (`skip`, `main content`, `listen`, `subscribe`, `menu`) is high across web runs of many sectors, while topical web words concentrate in the sectors they belong to; the reference cap keeps words that are genuinely topical in a title or scholarly corpus (`business`, `story`, `love`, `capital`). On the real data, with WS=3 and P=0.8, 217 terms are flagged; the report holds the grid over WS, W and P and the kept terms that failed exactly one criterion, so thresholds can be tuned by re-running. Calendar words (`december`) look like furniture to this rule (date stamps) and are flagged. In `--merged` mode no rates exist, so the rule becomes: contributed by at least W web runs and no non-web run.

Which runs are web: automatically, from each run's recorded provenance, not its name. A document counts as a scraped web page when its `provenance.jsonl` entry records `acquisition` wayback or commoncrawl, a capture-style `warc_id` (`<urn:...>` or `wayback:...`; `doaj-*` runs store a shard key there, which does not count), or `used_fulltext` true with a `fulltext_url` (publisher HTML), and a run is web when at least `--web-fraction` (default 0.25) of its documents are. On the real `derived/` the shares are 1.0 (wayback, commoncrawl), 0.46 to 0.64 (all `doaj-*`, where about half the records used scraped full-text pages and the rest are abstracts) and 0 for arXiv, STM, Europe PMC (JATS XML), scienceverse, crossbee and the title corpora, so any fraction between about 0.1 and 0.45 gives the same table; 0.25 sits in the gap. The table (run, class, basis, evidence) is printed and written to `filter-report.json`. `--web-prefix PREFIX` and `--scholarly-run NAME` are explicit overrides and win over the metadata; a run with no usable `provenance.jsonl` falls back to the `wayback-`/`commoncrawl-` name prefixes and the report says so (`fallback_name_prefix`). Trade-off: the scraped publisher pages of `doaj-*` runs are web runs, so they are filtered too (`--scope web`) and their high rates count as web evidence instead of shielding furniture such as `skip` and `main content`; the abstract-only half of a mixed run is filtered along with it, because classification is per run.

Scope: by default (`--scope web`) flagged terms are removed only from web runs. Every other run (scholarly and title corpora) is left untouched, is not copied to the output, and is listed under `untouched_runs` in the report. `--scope all` removes flagged terms from every selected run. The same scope applies to `--stoplist`, `--drop-empty-vectors` and `--min-context-size`.

Other options: `--stoplist FILE` (extra terms; `boilerplate-seed.txt` is a small SEED for it and for tests, not the mechanism), `--drop-empty-vectors`, `--min-context-size N` (terms whose vector has fewer than N context entries once removed terms are taken out of contexts; evaluated once, no cascade), `--min-field-terms N` (omit tiny fields; fields under `--degenerate-below` terms are always listed in the report).

The removed terms can be kept as sets of their own, so that filtered + removed equals the original. `--removed-output DIR` (a new directory) writes the complement in the same layout (`DIR/<run>/<field>/{nodes.tsv,edges.tsv,vectors.jsonl}`, per-run `graph-manifest.json`, `removed-terms.tsv`, `removed-manifest.json`): the removed terms' original node rows, exactly the edges the filter dropped (any edge with a removed endpoint), and the removed terms' original vector lines byte for byte, context entries included. For every run and field processed, filtered plus removed nodes and edges equal the source's. `--removed-global` adds `DIR/global/`: one set across runs and fields with summed `document_frequency`, one vector per term (sum of its unit vectors with equal weights, re-normalized, like `merge_derived.py` vectors mode) and `vector-sources.jsonl` listing where each term was removed. `--scope` applies, so by default only web runs appear.

~~~
python3 research/corpora/filter_terms.py --derived research/corpora/derived --output /path/to/filtered --removed-output /path/to/removed --removed-global
~~~

`--removed-own-output DIR` instead graphs the removed terms on their own co-occurrence: per run and field, the subgraph induced on the removed terms (edges with both endpoints removed, frequencies and rates unchanged), with `context_ppmi` and vectors recomputed on that subgraph by `render_graph`'s formula and L2-normalized; a term with no removed neighbour gets an empty vector. Source graphs hold pair counts, not text, so this means pairs of removed terms that co-occurred within the source window; the recomputed PPMI and vectors differ from the complement set's originals, which were computed against all terms. `--removed-own-global DIR` unions that over runs and fields (frequencies summed, rates averaged over the contributing graphs, PPMI and vectors recomputed as in `merge_derived.py --mode graph`): the boilerplate co-occurrence graph. Neither is available with `--merged`.

`--lexicon-output DIR` (a new directory) writes ONE self-contained lexicon of every term the filter removes, whatever the reason (`boilerplate`, `stoplist`, `empty_vector`, `small_context`, or `tiny_field` for terms of fields omitted by `--min-field-terms`), over the runs in scope (`--scope all` includes every run). `lexicon.tsv` has one row per term: all its reasons, `n_runs`, `n_fields`, `n_sectors`, summed `document_frequency`, mean and max `balanced_rate` in web runs, `reference_max` and `in_reference`, `web_top_decile_runs` and `web_top_decile_sectors`, the number of own neighbours, `has_own_vector`, `has_original_vector` and a compact `removed_from` list. `graph/` holds the cross-run co-occurrence graph of the filtered terms alone (`nodes.tsv`, `edges.tsv`, `vectors.jsonl`, PPMI and vectors recomputed within it). `original-vectors/` holds, for every filtered term, the sum of its source unit vectors across the runs it was removed from (equal weights, re-normalized) plus `vector-sources.jsonl`, so every term has a vector even when it is isolated in `graph/` (`has_own_vector` false); a term has no vector at all only when every source vector was empty, and `lexicon-manifest.json` lists those. The manifest records the criteria, run classification, source hashes and per-reason counts, and the run fails if the lexicon's terms differ from the filter's distinct removed terms. Use it as a stoplist (the `term` column, optionally restricted by reason, `n_runs` or `web_top_decile_sectors`) or as a source for avoiding cliches and commons (weights from `n_runs`, `n_sectors`, `web_mean_rate`, `document_frequency`; the vectors give each term's neighbours). `filter_terms.load_lexicon(DIR)` returns `{term: {reasons, scores..., own_vector, original_vector}}`.

~~~
python3 research/corpora/filter_terms.py --derived research/corpora/derived --output /path/to/filtered --lexicon-output /path/to/lexicon
~~~

Nothing is removed silently. Edges touching a removed term are dropped (their rates and PPMI are not recomputed); vectors lose removed terms and removed context entries and are re-L2-normalized. `filtered-terms.tsv` lists every removal (term, run, field, reason, evidence) and `filter-report.json` holds parameters, source manifest sha256s, per-field and per-reason counts, the top removed terms and the borderline kept terms. The output directory must not exist, output is deterministic, and files are capped by `--max-mib` (default 95). `provenance.jsonl` is not copied. The heuristic still removes some generic web-register words ("share", "please", "stories"); review `filtered-terms.tsv` before relying on a filtered copy.

## Pinned snapshots

Merged vectors (per field and global), the filtered copy, the removed sets and the lexicon are built from `derived/` and published as GitHub Release assets, not committed. `snapshots/<date>.json` pins each asset by sha256, with the source commit and the `derived/` tree hash. Verify with `sha256sum` against the pin. Current: `snapshots/2026-12-21.json` (release `v0.7.4`; every current run, superseded runs left out, filter thresholds as in the 2026-12-15 pin without the seed stoplist). Previous: `snapshots/2026-12-15.json` (release `0.5.1`). Merged and filtered outputs are Release assets, not committed, so the 95 MiB default of `--max-mib` (a git-size guard) need not bind them: the global vectors file is 78 MB and growing, so build snapshots with `--max-mib 1024` (Release assets allow 2 GB each). No splitting is needed.
