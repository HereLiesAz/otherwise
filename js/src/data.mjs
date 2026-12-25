// Locates the otherwise data files. $OTHERWISE_DATA, when set, is used alone; otherwise installed data packages, then the repository's data/ folder.
// Layout under a data root: core/, norms/, idioms/, vectors/, swow/. One package carries all of it:
//   @hereliesaz/otherwise-data  (mixed licenses; swow/ is CC BY-NC-ND 3.0, see its NOTICE.md and LICENSE-* files)
import { existsSync, readFileSync, statSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));

function roots() {
  // An explicit root is exclusive: a silent fallback would reload data (SWOW, say) the caller had removed.
  if (process.env.OTHERWISE_DATA) return [process.env.OTHERWISE_DATA];
  const found = [];
  for (const name of ['@hereliesaz/otherwise-data']) {
    try { found.push(dirname(fileURLToPath(import.meta.resolve(`${name}/package.json`)))); } catch { /* not installed */ }
  }
  found.push(join(here, '..', 'data'), join(here, '..', '..', 'data')); // skill bundle, then repository checkout
  return found;
}

/** Absolute path of a data file such as 'core/library.tsv', or a thrown error naming the file and where it was looked for. */
export function dataPath(rel) {
  const tried = roots();
  for (const root of tried) {
    const path = join(root, rel);
    if (existsSync(path)) return path;
  }
  throw new Error(`otherwise: data file "${rel}" not found. Install @hereliesaz/otherwise-data or set OTHERWISE_DATA. Looked in: ${tried.join(', ')}`);
}

/** Text of a data file (see dataPath). */
export const dataText = (rel) => readFileSync(dataPath(rel), 'utf8');

/** Directory of materialized research graphs: `evidence/` under the first data root that has one, else the repository's research/corpora/derived. Null when none. */
export function evidenceDir() {
  const candidates = roots().map((root) => join(root, 'evidence'));
  if (!process.env.OTHERWISE_DATA) candidates.push(join(here, '..', '..', 'research', 'corpora', 'derived'));
  return candidates.find((c) => existsSync(c) && statSync(c).isDirectory()) ?? null;
}
