// bin/select.mjs: choose one ranked pair the way the Infinite Prompts app does, and keep the history and votes that steer it.
//   pick   [--history FILE] [--ratings FILE] [--seed N] < ranked lines   -> one JSON object (the chosen pair)
//   record --history FILE --core "text" --anchor A --remote R --bridges "b1|b2"   -> appends a provenance record
//   vote   --ratings FILE --core "text" --vote 1|-1|0                             -> sets, reverses or clears a vote (0 clears)
// Ranked lines are `otherwise rank` output. The selection rule is the app's own (src/selection.mjs, from the original Infinite Prompts PWA):
// only the least-used eligible pairs are candidates; inside that tier the weight is novelty, nudged by the votes on earlier premises
// that used the same concepts; 20% of picks are uniform over the tier, and every candidate keeps a positive chance.
// History is a JSON array (at most 1,000 records, one per distinct premise); ratings are [{core, vote}]. Both live in files you choose.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { selectAssociation, rememberAssociation } from '../src/selection.mjs';

const [mode, ...rest] = process.argv.slice(2);
const flags = {};
for (let k = 0; k < rest.length; k++) if (rest[k].startsWith('--')) flags[rest[k].slice(2)] = rest[++k];

const fail = (message) => {
  console.error(`otherwise select: ${message}`);
  process.exit(1);
};
const load = (file, kind) => {
  if (!file || !existsSync(file)) return [];
  let data;
  try { data = JSON.parse(readFileSync(file, 'utf8')); } catch (e) { fail(`${file}: not valid JSON (${e.message})`); }
  if (!Array.isArray(data)) fail(`${file}: expected a JSON array of ${kind}`);
  return data;
};
const rng = (seed) => {
  if (seed === undefined) return Math.random;
  let state = Number(seed) >>> 0;
  return () => { state = (state + 0x6d2b79f5) >>> 0; let t = state; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
};

if (mode === 'pick') {
  let input = '';
  for await (const chunk of process.stdin) input += chunk;
  const ranked = input.split('\n').filter(Boolean).map((line) => {
    const f = line.split('\t');
    return { anchor: f[0], remote: f[1], novelty: Number(f[2]), observed: Number(f[3]), bridges: f[4].split('|'), semanticDistance: f[5] ? Number(f[5]) : null };
  });
  if (ranked.some((g) => !Number.isFinite(g.novelty) || !Number.isFinite(g.observed) || !g.bridges[0])) fail('stdin is not `otherwise rank` output');
  const history = load(flags.history, 'records').filter((r) => typeof r?.core === 'string' && typeof r.anchor === 'string' && typeof r.remote === 'string' && Array.isArray(r.bridges));
  const ratings = load(flags.ratings, '{core, vote} objects').filter((r) => typeof r?.core === 'string' && [1, -1].includes(r.vote));
  try {
    console.log(JSON.stringify(selectAssociation(ranked, history, ratings, rng(flags.seed))));
  } catch (e) {
    fail(e.message);
  }
} else if (mode === 'record') {
  const { history: file, core, anchor, remote, bridges } = flags;
  if (!file || !core || !anchor || !remote || !bridges) fail('usage: record --history FILE --core "text" --anchor A --remote R --bridges "b1|b2"');
  writeFileSync(file, `${JSON.stringify(rememberAssociation(load(file, 'records'), core.trim(), { anchor, remote, bridges: bridges.split('|').filter(Boolean) }), null, 1)}\n`);
} else if (mode === 'vote') {
  const { ratings: file, core, vote } = flags;
  if (!file || !core || !['1', '-1', '0'].includes(vote)) fail('usage: vote --ratings FILE --core "text" --vote 1|-1|0');
  const kept = load(file, '{core, vote} objects').filter((r) => r.core !== core.trim());
  if (vote !== '0') kept.unshift({ core: core.trim(), vote: Number(vote) });
  writeFileSync(file, `${JSON.stringify(kept, null, 1)}\n`);
} else fail('modes: pick, record, vote');
