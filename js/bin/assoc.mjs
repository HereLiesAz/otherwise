// bin/assoc.mjs: how associatively remote are two words, from a word-association file you supply.
//   otherwise assoc FILE WORD1 WORD2 [WORD3 ...] [--cue COL --response COL --strength COL]
// FILE is a CSV or TSV with a header row and one row per cue-response pair, such as the strength file
// from the Small World of Words norms (strength.SWOW-EN.R123.*.csv, tab-separated; smallworldofwords.org, CC BY-NC-ND, non-commercial, free download
// after a name-and-email form). Nothing is bundled or fetched. Column names are detected from the header
// (cue, response, and a column whose name contains "strength"); override with the flags if detection fails.
// Output per word pair: direct strength both ways and the cosine of their association vectors.
// Low cosine and zero direct strength mean remote in the supplied data, not remote in general.
import { readFileSync } from 'node:fs';

const fail = (message) => {
  console.error(`otherwise assoc: ${message}`);
  process.exit(1);
};

const args = process.argv.slice(2);
const flags = {};
const positional = [];
for (let k = 0; k < args.length; k++) {
  if (args[k].startsWith('--')) flags[args[k].slice(2)] = args[++k];
  else positional.push(args[k]);
}
const [file, ...words] = positional;
if (!file || words.length < 2) fail('usage: otherwise assoc FILE WORD1 WORD2 [WORD3 ...] [--cue COL --response COL --strength COL]');

const text = readFileSync(file, 'utf8').replace(/^﻿/, '');
const lines = text.split(/\r?\n/).filter(Boolean);
const delimiter = lines[0].includes('\t') ? '\t' : ',';
const header = lines[0].split(delimiter).map((h) => h.trim().replace(/^"|"$/g, ''));
const find = (flag, test, label) => {
  const idx = flag != null ? header.indexOf(flag) : header.findIndex(test);
  if (idx < 0) fail(`no ${label} column found; header is: ${header.join(' | ')}. Pass --${label} COLUMN.`);
  return idx;
};
const cueCol = find(flags.cue, (h) => /^cue$/i.test(h), 'cue');
const responseCol = find(flags.response, (h) => /^response$/i.test(h), 'response');
const strengthCol = find(flags.strength, (h) => /strength/i.test(h), 'strength');

const wanted = new Set(words.map((w) => w.toLowerCase()));
const vectors = new Map([...wanted].map((w) => [w, new Map()]));
for (const line of lines.slice(1)) {
  const f = line.split(delimiter).map((x) => x.trim().replace(/^"|"$/g, ''));
  const cue = f[cueCol]?.toLowerCase();
  if (!vectors.has(cue)) continue;
  const value = Number(f[strengthCol]);
  if (Number.isFinite(value)) vectors.get(cue).set(f[responseCol].toLowerCase(), value);
}
for (const [w, v] of vectors) if (!v.size) fail(`"${w}" is not a cue in ${file}; use a common single word (SWOW-EN has about 12,000 cues, so a phrase or coined id will miss)`);

const cosine = (a, b) => {
  let dot = 0, na = 0, nb = 0;
  for (const [k, x] of a) { na += x * x; if (b.has(k)) dot += x * b.get(k); }
  for (const x of b.values()) nb += x * x;
  return dot / Math.sqrt(na * nb);
};
console.log('word1\tword2\tdirect_1to2\tdirect_2to1\tcosine');
const list = [...wanted];
for (let i = 0; i < list.length; i++) {
  for (let j = i + 1; j < list.length; j++) {
    const [a, b] = [vectors.get(list[i]), vectors.get(list[j])];
    console.log([list[i], list[j], a.get(list[j]) ?? 0, b.get(list[i]) ?? 0, cosine(a, b).toFixed(4)].join('\t'));
  }
}
