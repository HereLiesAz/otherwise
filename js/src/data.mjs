// Locates the otherwise data files. Order: $OTHERWISE_DATA, installed data packages, the repository's data/ folder.
// Layout under a data root: core/, norms/, idioms/, vectors/, swow/. Packages split it:
//   @hereliesaz/otherwise-data       core/, norms/, idioms/, vectors/
//   @hereliesaz/otherwise-data-swow  swow/  (CC BY-NC-ND 3.0; see its LICENSE and NOTICE.md)
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));

function roots() {
  const found = [];
  if (process.env.OTHERWISE_DATA) found.push(process.env.OTHERWISE_DATA);
  for (const name of ['@hereliesaz/otherwise-data', '@hereliesaz/otherwise-data-swow']) {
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
  throw new Error(`otherwise: data file "${rel}" not found. Install @hereliesaz/otherwise-data${rel.startsWith('swow/') ? '-swow' : ''} or set OTHERWISE_DATA. Looked in: ${tried.join(', ')}`);
}

/** Text of a data file (see dataPath). */
export const dataText = (rel) => readFileSync(dataPath(rel), 'utf8');
