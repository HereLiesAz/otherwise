// bin/otherwise rank: CLI over the compiled Kotlin engine. All ranking, validation, remoteness and prompt text come from the
// runtime; this file only reads files and formats lines.
//   stdin JSON {rows, observations, embeddings, words}  ->  ranked pairs, one per line
//     --library            merge data/core/library.tsv under the supplied rows (supplied ids win)
//     --anchors id1,id2    rank only these PROBLEM_TENSION ids (others are dropped)
//     --no-vectors         turn off the bundled MiniLM vectors (data/vectors/vectors.tsv), which are on by default and add a cosine distance
//                          for every concept that has one; vectors supplied as "embeddings" in the input override the bundled ones
//     --no-word-vectors    turn off the SWOW-derived word vectors (data/swow/word-vectors.tsv), which are on by default and decide the cosine distance of every
//                          pair whose two concepts have a cue word; other pairs keep the MiniLM distance. --word-vectors is accepted and does nothing
//     --history FILE       JSON array of earlier choices (see select.mjs); those pairs count as observed and are penalized
//     --swow [DIR]         append swow_hops and swow_cost columns (association-graph distance; higher cost = more remote)
//     --remote-weight W    add W x remoteness (cost scaled 0..1 between the 10th and 90th percentile of the tension's candidates) to novelty; default 0
//     (default)            after the ranked rows, a line "#evidence" and one JSON object per ranked pair: observed research evidence from the bundled graphs
//                          (src/secondary.mjs). The ranked rows are exactly what they are without it
//     --no-secondary       leave the evidence section out
//     --secondary DIR      read evidence from this directory instead of the bundled graphs
//     --secondary-json FILE  also write the evidence to this file
//     --secondary-limit N  evidence items per field (default 5)
//     --secondary-pairs N  pairs, best first, that get evidence (default 20; 0 = all)
//     --keep-bundled-vectors  use the bundled MiniLM vectors beside supplied embeddings (same encoder only)
//   --prompt MODE ANCHOR REMOTE "bridge1|bridge2" [DEVICE] [--norms FILE] [--idiom-min X]  ->  synthesis prompt plus reference blocks
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { rankAssociations, synthesisPromptWithContext, parseConceptRows, AssociationIndex, WordVectorIndex } from '../engine/index.mjs';
import { dataText, dataPath, evidenceDir } from '../src/data.mjs';
import { SecondaryGraph, termsFor } from '../src/secondary.mjs';

const MODES = ['PROBLEM_SOLVING', 'RHETORICAL_REFRAME', 'CREATIVE_WRITING', 'IMAGE_PREMISE'];
const lines = (body) => body.split('\n').filter((l) => l && !l.startsWith('#'));
const argv = process.argv;
const flag = (name) => argv.indexOf(name);
const value = (name) => { const i = flag(name); return i > 0 ? argv[i + 1] : undefined; };

const fail = (message) => {
  console.error(`otherwise rank: ${message}`);
  process.exit(1);
};

const promptAt = flag('--prompt');
if (promptAt > 0) {
  const takesValue = ['--norms', '--idiom-min'];
  const positional = argv.slice(promptAt + 1).filter((a, k, all) => !takesValue.includes(a) && !takesValue.includes(all[k - 1]));
  const [mode, anchor, remote, bridges = '', device = 'chiasmus'] = positional;
  if (!MODES.includes(mode)) fail(`MODE must be one of ${MODES.join(', ')}; got "${mode}"`);
  if (!anchor || !remote) fail('usage: --prompt MODE ANCHOR REMOTE "bridge1|bridge2" [DEVICE] [--norms FILE] [--idiom-min X]');
  const idiomMin = value('--idiom-min') === undefined ? 0.4 : Number(value('--idiom-min'));
  if (!Number.isFinite(idiomMin)) fail('--idiom-min needs a number between 0 and 1');
  if (flag('--norms') > 0 && !value('--norms')) fail('--norms needs a file path');
  const norms = value('--norms') ? readFileSync(value('--norms'), 'utf8') : '';
  console.log(synthesisPromptWithContext(anchor, remote, bridges, mode, device, dataText('core/definitions.tsv'), dataText('core/lexicon.tsv'), norms, dataText('idioms/idioms.tsv'), idiomMin));
} else {
  let input = '';
  for await (const chunk of process.stdin) input += chunk;
  let parsed;
  try {
    parsed = JSON.parse(input.trim() || '{}');
  } catch (e) {
    fail(`stdin is not valid JSON (${e.message})`);
  }
  const isObject = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
  if (!isObject(parsed)) fail('stdin must be a JSON object');
  const strings = (v) => Array.isArray(v) && v.every((x) => typeof x === 'string');
  for (const key of ['rows', 'observations', 'embeddings']) if (parsed[key] !== undefined && !strings(parsed[key])) fail(`"${key}" must be an array of strings`);
  if (parsed.words !== undefined && !(isObject(parsed.words) && strings(Object.values(parsed.words)))) fail('"words" must be an object of id to word');
  const { embeddings: supplied = [] } = parsed;
  let rows = parsed.rows ?? [];
  const observations = [...(parsed.observations ?? [])];

  if (flag('--library') > 0) {
    const have = new Set(rows.map((r) => r.split('\t')[0]));
    rows = [...rows, ...lines(dataText('core/library.tsv')).filter((l) => !have.has(l.split('\t')[0]))];
  }
  const a = flag('--anchors');
  const dropped = new Set();
  if (a > 0) {
    const keep = new Set((argv[a + 1] ?? '').split(',').filter(Boolean));
    if (!keep.size) fail('--anchors needs a comma-separated list of PROBLEM_TENSION ids');
    const tensions = new Set(rows.filter((r) => r.split('\t')[1] === 'PROBLEM_TENSION').map((r) => r.split('\t')[0]));
    for (const id of keep) if (!tensions.has(id)) fail(`--anchors: "${id}" is not a PROBLEM_TENSION row`);
    for (const id of tensions) if (!keep.has(id)) dropped.add(id);
    rows = rows.filter((r) => { const f = r.split('\t'); return f[1] !== 'PROBLEM_TENSION' || keep.has(f[0]); });
  }

  // A bridge named in a row but never declared gets an empty MECHANISM_BRIDGE row; every one is listed so none is added silently.
  const declared = new Set(rows.map((r) => r.split('\t')).filter((f) => f[1] === 'MECHANISM_BRIDGE').map((f) => f[0]));
  const added = [];
  for (const row of rows) {
    const f = row.split('\t');
    if (f.length !== 4) continue;
    for (const b of f[3].split('|').filter(Boolean)) if (!declared.has(b)) { declared.add(b); added.push(b); }
  }
  if (added.length) console.error(`otherwise rank: added ${added.length} missing MECHANISM_BRIDGE row(s): ${added.join(', ')}`);
  rows = [...rows, ...added.map((b) => `${b}\tMECHANISM_BRIDGE\t\t`)];
  try {
    rows = [...parseConceptRows(rows.join('\n'))]; // also drops blank and "#" rows
  } catch (e) {
    fail(e.message);
  }

  const known = new Set(rows.map((r) => r.split('\t')[0]));
  const suppliedIds = new Set();
  const own = supplied.filter((row) => !dropped.has(row.split('\t')[0]));
  own.forEach((row, n) => {
    const f = row.split('\t');
    if (f.length !== 2 || !known.has(f[0]) || suppliedIds.has(f[0])) fail(`embedding ${n}: need "id<TAB>v1,v2,..." with a known, unique id`);
    suppliedIds.add(f[0]);
  });
  const embeddings = [...own];
  // Cosine is only meaningful inside one encoder, so supplied vectors are used alone unless the caller says they come
  // from the bundled encoder.
  if (own.length && flag('--no-vectors') < 0 && flag('--keep-bundled-vectors') < 0) {
    console.error('otherwise rank: using the supplied embeddings only; --keep-bundled-vectors adds the bundled ones if both come from the same encoder');
  } else if (flag('--no-vectors') < 0) {  // on by default; --vectors is accepted and does nothing
    let bundled = lines(dataText('vectors/vectors.tsv')).filter((l) => known.has(l.split('\t')[0]) && !suppliedIds.has(l.split('\t')[0]));
    // Supplied vectors of another dimension cannot be compared with the bundled ones; use the supplied set alone.
    const dim = (row) => row.split('\t')[1].split(',').length;
    if (bundled.length && own.some((e) => dim(e) !== dim(bundled[0]))) {
      console.error('otherwise rank: supplied embeddings differ in dimension from the bundled vectors; not appending bundled vectors');
      bundled = [];
    }
    embeddings.push(...bundled);
    const concepts_ = new Set(rows.filter((r) => r.split('\t')[1] !== 'MECHANISM_BRIDGE').map((r) => r.split('\t')[0]));
    const concepts = concepts_.size;
    if (bundled.length) console.error(`otherwise rank: bundled vectors cover ${embeddings.filter((e) => concepts_.has(e.split('\t')[0])).length} of ${concepts} concepts; pairs without both vectors have no cosine`);
  }
  if (flag('--history') > 0) {
    const file = value('--history');
    if (!file) fail('--history needs a file path');
    let history;
    try { history = existsSync(file) ? JSON.parse(readFileSync(file, 'utf8')) : []; } catch (e) { fail(`${file}: ${e.message}`); }
    if (!Array.isArray(history)) fail(`${file}: expected a JSON array`);
    for (const h of history) if (h?.anchor && h?.remote) observations.push(`${h.anchor}\t${h.remote}`);
  }

  const swowAt = flag('--swow');
  const weight = value('--remote-weight') === undefined ? 0 : Number(value('--remote-weight'));
  if (!Number.isFinite(weight) || weight < 0) fail('--remote-weight needs a number of at least 0');
  let costs = [];
  let index = null;
  const wordOf = new Map(lines(dataText('core/swow-words.tsv')).map((l) => l.split('\t')));
  if (swowAt > 0 || weight > 0) {
    const next = argv[swowAt + 1];
    const dir = swowAt > 0 && next && !next.startsWith('--') ? next : null;
    for (const [id, w] of Object.entries(parsed.words ?? {})) wordOf.set(id, w);
    let edges = dir ? `${dir}/edges.tsv` : null;
    try { edges ??= dataPath('swow/edges.tsv'); } catch { console.error('otherwise rank: no swow/edges.tsv in this data directory; remoteness is unknown'); }
    if (edges) {
      try { index = new AssociationIndex(readFileSync(edges, 'utf8')); } catch (e) { fail(e.message); }
      costs = index.costs([...wordOf].map(([id, w]) => `${id}\t${w}`).join('\n'), rows);
    }
  }
  for (const [id, w] of Object.entries(parsed.words ?? {})) wordOf.set(id, w);
  let wordVectors = [];
  if (flag('--no-word-vectors') < 0) {
    let table = null;
    try { table = dataText('swow/word-vectors.tsv'); } catch (e) { if (flag('--word-vectors') > 0) throw e; console.error('otherwise rank: no swow/word-vectors.tsv in this data directory; using MiniLM distances only'); }
    if (table) wordVectors = new WordVectorIndex(table).rows([...wordOf].map(([id, w]) => `${id}\t${w}`).join('\n'), rows);
  }
  const out = rankAssociations(rows, observations, embeddings, costs, weight, wordVectors).map((line) => {
    const f = line.split('\t');
    const base = f.slice(0, 6);
    if (!(swowAt > 0)) return base.join('\t');
    const found = index?.path((wordOf.get(f[0]) ?? f[0]).toLowerCase(), (wordOf.get(f[1]) ?? f[1]).toLowerCase());
    const [hops, cost] = found ? found.split('\t') : ['', ''];
    return [...base, hops, cost ? Number(cost).toFixed(3) : ''].join('\t');
  });
  let evidence = null;
  if (flag('--no-secondary') < 0) {
    const dir = flag('--secondary') > 0 ? value('--secondary') : evidenceDir();
    if (flag('--secondary') > 0 && (!dir || dir.startsWith('--'))) fail('--secondary needs a directory of materialized graphs');
    const limit = value('--secondary-limit') === undefined ? 5 : Number(value('--secondary-limit'));
    if (!Number.isInteger(limit) || limit < 0) fail('--secondary-limit needs a nonnegative integer');
    const pairs = value('--secondary-pairs') === undefined ? 20 : Number(value('--secondary-pairs'));
    if (!Number.isInteger(pairs) || pairs < 0) fail('--secondary-pairs needs a nonnegative integer');
    if (!dir) console.error('otherwise rank: no research evidence found (install @hereliesaz/otherwise-data or pass --secondary DIR); ranking without it');
    else {
      let graph;
      try { graph = new SecondaryGraph(dir); } catch (e) { fail(e.message); }
      if (pairs && out.length > pairs) console.error(`otherwise rank: research evidence for the top ${pairs} of ${out.length} pairs; --secondary-pairs 0 for all`);
      evidence = (pairs ? out.slice(0, pairs) : out).map((line) => {
        const [anchor, remote] = line.split('\t');
        const pair = { anchor, remote, bridge: {} };
        for (const a of termsFor(anchor, wordOf)) for (const b of termsFor(remote, wordOf)) {
          for (const [field, hits] of Object.entries(graph.bridge(a, b, limit))) (pair.bridge[field] ??= []).push(...hits);
        }
        pair.anchor_evidence = Object.fromEntries(termsFor(anchor, wordOf).map((t) => [t, graph.evidence(t, limit)]));
        pair.remote_evidence = Object.fromEntries(termsFor(remote, wordOf).map((t) => [t, graph.evidence(t, limit)]));
        return pair;
      });
    }
  }
  if (flag('--secondary-json') > 0) {
    if (!evidence) fail('--secondary-json needs research evidence, which --no-secondary or a missing evidence directory leaves out');
    writeFileSync(value('--secondary-json'), `${JSON.stringify(evidence, null, 2)}\n`);
  }
  if (evidence?.length) out.push('#evidence', ...evidence.map((p) => JSON.stringify(p)));
  console.log(out.join('\n'));
}
