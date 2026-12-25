// Secondary research evidence: observed term graphs and sparse context vectors (JS port of python/otherwise/secondary.py).
// Reads the per-field outputs of research/corpora/corpus_graph.py (nodes.tsv, vectors.jsonl, graph-manifest.json). It never alters
// primary ranks and asserts no mechanism: results are document-level co-occurrence evidence, grouped by field, each field capped at
// the same quota. Every source keeps its own context space; vectors are compared only inside their own space.
// The research corpora carry noncommercial and attribution terms and are not bundled; callers must supply the directory.
import { readFileSync, readdirSync, existsSync, statSync } from 'node:fs';
import { join, basename, dirname, resolve } from 'node:path';

export const EXCLUDED_FIELDS = new Set(['benchmark--crossbee', 'creative--archives_and_libraries']);

export const normalize = (term) => (String(term).toLowerCase().match(/[a-z0-9]+/g) ?? []).join(' ');

const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
// Six decimals, computed the same way in Python, JS and Kotlin.
const round6 = (x) => Math.floor(x * 1e6 + 0.5) / 1e6;
const top = (items, limit) => items.sort((a, b) => b[1] - a[1] || cmp(a[0], b[0])).slice(0, limit).map(([term, weight]) => ({ term, weight: round6(weight) }));

const lengthOf = (v) => Math.sqrt(Object.values(v).reduce((s, w) => s + w * w, 0));

// Context vectors are plain JSON objects and terms like "constructor" are ordinary words: own properties only.
const weightOf = (v, t) => (Object.hasOwn(v, t) ? v[t] : 0);

const cosine = (a, b, n) => {
  const [small, large] = Object.keys(a).length > Object.keys(b).length ? [b, a] : [a, b];
  let dot = 0;
  for (const t of Object.keys(small)) dot += small[t] * weightOf(large, t);
  return n ? dot / n : 0;
};

const walk = (dir) => readdirSync(dir).sort().flatMap((name) => {
  const p = join(dir, name);
  return statSync(p).isDirectory() ? walk(p) : name === 'nodes.tsv' ? [p] : [];
});

class Space {
  constructor(collection, field, recordKind, directory) {
    Object.assign(this, { collection, field, recordKind, directory });
    this.nodes = new Map();
    const [, ...rows] = readFileSync(join(directory, 'nodes.tsv'), 'utf8').split('\n').filter(Boolean);
    for (const row of rows) { const [term, df, rate] = row.split('\t'); this.nodes.set(term, [Number(df), Number(rate)]); }
    this._vectors = null;
    this._norms = new Map();
  }
  norm(term) {
    if (!this._norms.has(term)) this._norms.set(term, lengthOf(this.vectors.get(term) ?? {}));
    return this._norms.get(term);
  }
  get vectors() {
    if (!this._vectors) {
      this._vectors = new Map();
      for (const line of readFileSync(join(this.directory, 'vectors.jsonl'), 'utf8').split('\n')) {
        if (line.trim()) { const row = JSON.parse(line); this._vectors.set(row.term, row.context); }
      }
    }
    return this._vectors;
  }
  label() { return { collection: this.collection, record_kind: this.recordKind }; }
}

const sortedObject = (map) => Object.fromEntries([...map].sort((a, b) => cmp(a[0], b[0])));

/** Lookup over every materialized graph below `root` (any depth). */
/** Names in a derived-superseded.txt: one directory name per line, `#` comments. */
export const readSuperseded = (path) => readFileSync(path, 'utf8').split('\n').map((l) => l.trim()).filter((l) => l && !l.startsWith('#'));

export class SecondaryGraph {
  /** Collections named in `superseded` are skipped (a newer run replaced them). Left undefined, the list is read from
   * derived-superseded.txt beside a directory named `derived`; pass [] to load every collection. */
  constructor(root, exclude = EXCLUDED_FIELDS, superseded = undefined) {
    if (!existsSync(root) || !statSync(root).isDirectory()) throw new Error(`secondary evidence directory not found: ${root}`);
    const excluded = new Set(exclude);
    const listing = join(dirname(resolve(root)), 'derived-superseded.txt');
    const retired = new Set(superseded ?? (basename(resolve(root)) === 'derived' && existsSync(listing) ? readSuperseded(listing) : []));
    this.spaces = [];
    for (const nodes of walk(root)) {
      const directory = dirname(nodes);
      if (excluded.has(basename(directory)) || retired.has(basename(dirname(directory))) || !existsSync(join(directory, 'vectors.jsonl'))) continue;
      const manifest = join(dirname(directory), 'graph-manifest.json');
      const kind = existsSync(manifest) ? JSON.parse(readFileSync(manifest, 'utf8')).record_kind ?? 'unknown' : 'unknown';
      this.spaces.push(new Space(basename(dirname(directory)), basename(directory), kind, directory));
    }
    if (!this.spaces.length) throw new Error(`no materialized graphs under ${root}`);
    this._memo = new Map();
  }

  fields() { return [...new Set(this.spaces.map((s) => s.field))].sort(cmp); }

  /** Observed frequency, strongest context terms and most similar terms, per field. */
  evidence(term, limit = 5) {
    if (limit < 0) throw new RangeError('limit must be nonnegative');
    const wanted = normalize(term);
    const key = `${limit}\t${wanted}`;
    if (this._memo.has(key)) return this._memo.get(key); // a term recurs across many ranked pairs
    const found = new Map();
    for (const space of this.spaces) {
      if (!space.nodes.has(wanted)) continue;
      const [frequency, rate] = space.nodes.get(wanted);
      const vector = space.vectors.get(wanted) ?? {};
      const similar = [];
      const keys = Object.keys(vector);
      // A vector sharing no context term has cosine 0 and is never listed, so skip it outright.
      if (keys.length) for (const [t, v] of space.vectors) if (t !== wanted && keys.some((k) => Object.hasOwn(v, k))) {
        const c = cosine(vector, v, space.norm(wanted) * space.norm(t));
        if (c > 0) similar.push([t, c]);
      }
      if (!found.has(space.field)) found.set(space.field, []);
      found.get(space.field).push({
        ...space.label(), term: wanted, document_frequency: frequency, balanced_rate: rate,
        context: top(Object.entries(vector), limit), similar: top(similar, limit),
      });
    }
    const result = sortedObject(found);
    this._memo.set(key, result);
    return result;
  }

  /** Context shared by two terms inside the same space; spaces lacking either term are skipped. */
  bridge(first, second, limit = 5) {
    if (limit < 0) throw new RangeError('limit must be nonnegative');
    const a = normalize(first), b = normalize(second);
    const found = new Map();
    for (const space of this.spaces) {
      if (!space.nodes.has(a) || !space.nodes.has(b) || a === b) continue;
      const va = space.vectors.get(a) ?? {}, vb = space.vectors.get(b) ?? {};
      const shared = Object.keys(va).filter((t) => Object.hasOwn(vb, t)).map((t) => [t, Math.min(va[t], vb[t])]);
      if (!found.has(space.field)) found.set(space.field, []);
      found.get(space.field).push({
        ...space.label(), first: a, second: b, cosine: round6(cosine(va, vb, space.norm(a) * space.norm(b))),
        direct_context: round6(Math.max(weightOf(va, b), weightOf(vb, a))), shared_context: top(shared, limit),
      });
    }
    return sortedObject(found);
  }
}

/** Candidate lookup terms for a concept id: its SWOW word if known, then its spelled-out id. */
export const termsFor = (identifier, words = new Map()) => {
  const get = words instanceof Map ? words.get(identifier) : words[identifier];
  const candidates = [get ? normalize(get) : '', normalize(identifier.replaceAll('_', ' '))].filter(Boolean);
  return candidates.filter((c, i) => !candidates.slice(0, i).includes(c));
};
