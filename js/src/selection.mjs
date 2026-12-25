// Selection, history and votes: the JS layer of the original Infinite Prompts PWA (app/creativity.mjs),
// without the app's own concept catalog or any image-prompt instruction. The graph algorithm itself is not here;
// it is the compiled Kotlin engine (see ../engine and index.mjs). There is deliberately no duplicate JS graph algorithm.
import { preferenceScorer } from './feedback.mjs';

export const ASSOCIATION_KEY = 'otherwise.associations';
const LIMIT = 1000;

/** Keep persisted provenance records whose concepts and bridges exist in `rows` (concept row text, see parseConceptRows). */
export function associationHistory(saved, rows) {
  if (!Array.isArray(saved)) return [];
  const known = new Set(rows.map((x) => x.split('\t')[0]));
  const mechanisms = new Set(rows.map((x) => x.split('\t')).filter((f) => f[1] === 'MECHANISM_BRIDGE').map((f) => f[0]));
  return saved.filter((x) => typeof x?.core === 'string' && known.has(x.anchor) && known.has(x.remote) && Array.isArray(x.bridges) && x.bridges.every((b) => mechanisms.has(b))).slice(0, LIMIT);
}

/** Record only successfully generated premises; the same exact core cannot earn duplicate credit. */
export function rememberAssociation(history, core, gap) {
  return [{ core, anchor: gap.anchor, remote: gap.remote, bridges: [...gap.bridges] }, ...history.filter((x) => x.core !== core)].slice(0, LIMIT);
}

/** Select only least-used eligible pairs, using bounded preference evidence within that
 * novelty tier. Every candidate retains positive probability. Ratings are rebuilt from
 * current votes; reversing or clearing a vote retracts the corresponding evidence.
 */
export function selectAssociation(ranked, history, ratings, rng = Math.random) {
  if (!ranked.length) throw Error('No coherent graph association found.');
  const min = Math.min(...ranked.map((x) => x.observed));
  const fresh = ranked.filter((x) => x.observed === min);
  const votes = new Map(ratings.map((x) => [x.core, x.vote]));
  const learned = new Map();
  for (const item of history) {
    const vote = votes.get(item.core);
    if (vote === undefined) continue;
    for (const key of [item.anchor, item.remote, ...item.bridges]) {
      const stat = learned.get(key) || { sum: 0, count: 0 };
      stat.sum += vote; stat.count++; learned.set(key, stat);
    }
  }
  const lexical = preferenceScorer(ratings);
  if (rng() < 0.2) return fresh[Math.floor(rng() * fresh.length)];
  const weights = fresh.map((gap) => {
    const keys = [gap.anchor, gap.remote, ...gap.bridges];
    const affinity = keys.reduce((sum, k) => { const e = learned.get(k); return sum + (e ? e.sum / (e.count + 2) : 0); }, 0) / keys.length;
    return Math.max(0.05, gap.novelty) * (1 + 0.5 * affinity + 0.2 * lexical(keys.join(' ')));
  });
  let ticket = rng() * weights.reduce((a, b) => a + b, 0);
  for (let i = 0; i < fresh.length; i++) { ticket -= weights[i]; if (ticket < 0) return fresh[i]; }
  return fresh.at(-1);
}

/** Parse `otherwise rank` / rankAssociations output lines into gap objects for selectAssociation. */
export function parseRanked(lines) {
  const end = lines.indexOf('#evidence'); // `rank` appends research evidence after this marker
  return (end < 0 ? lines : lines.slice(0, end)).filter(Boolean).map((line) => {
    const f = line.split('\t');
    return { anchor: f[0], remote: f[1], novelty: Number(f[2]), observed: Number(f[3]), bridges: f[4].split('|'), semanticDistance: f[5] ? Number(f[5]) : null };
  });
}

/** Rank `rows` with the compiled engine against the pairs already used in `history`, then pick the next pair. */
export async function nextAssociation(rows, history, ratings, rng = Math.random, load = () => import('../engine/index.mjs')) {
  const { rankAssociations } = await load();
  const observations = history.map((x) => [x.anchor, x.remote].join('\t'));
  const ranked = parseRanked(rankAssociations(rows, observations));
  if (ranked.some((x) => !Number.isFinite(x.novelty) || !Number.isFinite(x.observed) || !x.bridges[0])) throw Error('Invalid graph runtime response.');
  return selectAssociation(ranked, history, ratings, rng);
}
