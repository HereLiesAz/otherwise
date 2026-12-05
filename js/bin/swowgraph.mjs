// bin/swowgraph.mjs: turn Small World of Words files you downloaded into a local association graph, and query it.
//   build:  otherwise swow build STRENGTH_R123.csv OUT_DIR [--r1 STRENGTH_R1.csv] [--cues CUESTATS.csv] [--responses RESPONSESTATS.csv] [--top 20]
//   path:   otherwise swow path OUT_DIR WORD1 WORD2
//   near:   otherwise swow near OUT_DIR WORD [N]
// Writes OUT_DIR/nodes.tsv and OUT_DIR/edges.tsv. The graph is derived from SWOW (CC BY-NC-ND 3.0, non-commercial);
// a copy built from SWOW-EN18 ships in @hereliesaz/otherwise-data-swow (see its NOTICE.md). Use OUT_DIR "bundled" to query it.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { AssociationIndex } from '../engine/index.mjs';
import { dataPath, dataText } from '../src/data.mjs';

const fail = (m) => { console.error(`otherwise swow: ${m}`); process.exit(1); };
const strip = (s) => s.replace(/^"|"$/g, '');
const rows = (file) => {
  const lines = readFileSync(file, 'utf8').replace(/^﻿/, '').split(/\r?\n/).filter(Boolean);
  const d = lines[0].includes('\t') ? '\t' : ',';
  const head = lines[0].split(d).map(strip);
  return { head, data: lines.slice(1).map((l) => l.split(d).map(strip)) };
};
const col = (head, test, file) => {
  const i = head.findIndex(test);
  if (i < 0) fail(`${file}: expected column not found; header is ${head.join(' | ')}`);
  return i;
};

const [mode, ...rest] = process.argv.slice(2);

if (mode === 'build') {
  const flags = {}, pos = [];
  for (let k = 0; k < rest.length; k++) rest[k].startsWith('--') ? (flags[rest[k].slice(2)] = rest[++k]) : pos.push(rest[k]);
  const [strengthFile, outDir] = pos;
  if (!strengthFile || !outDir) fail('usage: build STRENGTH_R123.csv OUT_DIR [--r1 FILE] [--cues FILE] [--responses FILE] [--top N]');
  const top = Number(flags.top ?? 20);
  const { head, data } = rows(strengthFile);
  const c = col(head, (h) => h === 'cue', strengthFile), r = col(head, (h) => h === 'response', strengthFile);
  const s = col(head, (h) => /strength/i.test(h), strengthFile);
  const byCue = new Map();
  for (const f of data) {
    const v = Number(f[s]);
    if (!Number.isFinite(v) || v <= 0) continue;
    if (!byCue.has(f[c])) byCue.set(f[c], []);
    byCue.get(f[c]).push([f[r], v]);
  }
  const r1 = new Map();
  if (flags.r1) {
    const t = rows(flags.r1);
    const [c1, r1c, s1] = [col(t.head, (h) => h === 'cue', flags.r1), col(t.head, (h) => h === 'response', flags.r1), col(t.head, (h) => /strength/i.test(h), flags.r1)];
    for (const f of t.data) r1.set(`${f[c1]}\t${f[r1c]}`, Number(f[s1]));
  }
  const edges = [];
  for (const [cue, list] of byCue) {
    list.sort((a, b) => b[1] - a[1]);
    for (const [resp, v] of list.slice(0, top)) {
      if (resp === cue) continue;
      edges.push([cue, resp, v.toFixed(6), flags.r1 ? (r1.get(`${cue}\t${resp}`) ?? 0).toFixed(6) : '']);
    }
  }
  const nodeIds = new Set(edges.flatMap((e) => [e[0], e[1]]));
  const attrs = new Map();
  if (flags.cues) {
    const t = rows(flags.cues);
    const [ci, cov, ent] = [col(t.head, (h) => h === 'cue', flags.cues), col(t.head, (h) => h === 'coverage', flags.cues), col(t.head, (h) => h === 'H', flags.cues)];
    for (const f of t.data) attrs.set(f[ci], { coverage: f[cov], entropy: f[ent] });
  }
  const popularity = new Map();
  if (flags.responses) {
    const t = rows(flags.responses);
    const [ri, fi] = [col(t.head, (h) => h === 'response', flags.responses), col(t.head, (h) => h === 'Freq.R123', flags.responses)];
    for (const f of t.data) popularity.set(f[ri], f[fi]);
  }
  mkdirSync(outDir, { recursive: true });
  writeFileSync(`${outDir}/nodes.tsv`, ['word\tis_cue\tcoverage\tentropy\tresponse_freq_r123', ...[...nodeIds].sort().map((w) => [w, byCue.has(w) ? 1 : 0, attrs.get(w)?.coverage ?? '', attrs.get(w)?.entropy ?? '', popularity.get(w) ?? ''].join('\t'))].join('\n') + '\n');
  writeFileSync(`${outDir}/edges.tsv`, ['cue\tresponse\tstrength_r123\tstrength_r1', ...edges.map((e) => e.join('\t'))].join('\n') + '\n');
  console.log(`nodes ${nodeIds.size}, edges ${edges.length} (top ${top} responses per cue)`);
} else if (mode === 'path' || mode === 'near') {
  const [dir, a, b, n] = rest;
  if (!dir || !a) fail(`usage: ${mode} OUT_DIR WORD${mode === 'path' ? ' WORD2' : ' [N]'}  (OUT_DIR "bundled" uses the packaged graph; a library concept id stands for its cue word)`);
  const index = new AssociationIndex(readFileSync(dir === 'bundled' ? dataPath('swow/edges.tsv') : `${dir}/edges.tsv`, 'utf8'));
  const cue = new Map(dataText('core/swow-words.tsv').split('\n').filter((l) => l && !l.startsWith('#')).map((l) => l.split('\t')));
  const [x, y] = [(cue.get(a) ?? a).toLowerCase(), (cue.get(b) ?? b)?.toLowerCase()];
  if (mode === 'near') {
    const rows = index.near(x, Number(n ?? b ?? 15));
    if (!rows.length) fail(`"${x}" is not in the graph`);
    rows.forEach((line) => { const [w, v] = line.split('\t'); console.log(`${w}\t${Number(v).toFixed(4)}`); });
  } else {
    if (!y) fail('path needs two words');
    const found = index.path(x, y);
    if (found) {
      const [hops, cost, chain] = found.split('\t');
      console.log(`${x}\t${y}\thops ${hops}\tcost ${Number(cost).toFixed(3)}\t${chain}`);
    } else console.log(`${x}\t${y}\tno path within the stored edges, or a word is not in the graph`);
  }
} else fail('modes: build, path, near');
