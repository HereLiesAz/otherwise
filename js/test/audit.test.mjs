// Regressions for audited defects (the Python and Kotlin suites hold the same cases for those ports). Run: npm test
import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { cpSync, mkdtempSync, mkdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseRanked } from '../src/selection.mjs';

const at = (p) => fileURLToPath(new URL(p, import.meta.url));
const run = (name, args = [], input = '', env = {}) =>
  spawnSync('node', [at(`../bin/${name}`), ...args], { input, encoding: 'utf8', maxBuffer: 1 << 27, env: { ...process.env, ...env } });
const temp = () => mkdtempSync(join(tmpdir(), 'ow-'));
const space = (vectors) => {
  const root = temp();
  const dir = join(root, 'papers', 'science--physics');
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(root, 'papers', 'graph-manifest.json'), JSON.stringify({ record_kind: 'title' }));
  writeFileSync(join(dir, 'nodes.tsv'), `term\tdocument_frequency\tbalanced_rate\n${Object.keys(vectors).map((t) => `${t}\t1\t0.5`).join('\n')}\n`);
  writeFileSync(join(dir, 'vectors.jsonl'), Object.entries(vectors).map(([term, context]) => JSON.stringify({ term, context })).join('\n'));
  return root;
};
const LIB = ['--library', '--anchors', 'surge_then_lull,bottleneck_jam'];

test('rank output with an evidence section can be read back', () => {
  assert.equal(parseRanked(['a\tb\t1.0\t0.0\tm', '#evidence', '{"anchor":"a"}']).length, 1);
  const ranked = run('rank.mjs', [...LIB, '--secondary', space({ wave: { pulse: 1 } })], '{}');
  assert.equal(ranked.status, 0, ranked.stderr);
  const [rows, evidence] = ranked.stdout.trim().split('\n#evidence\n');
  assert.equal(evidence.split('\n').length, 20);
  assert.ok(rows.split('\n').length > 20);
  const picked = run('select.mjs', ['pick', join(temp(), 'history.json')], ranked.stdout);
  assert.equal(picked.status, 0, picked.stderr);
});

test('context terms named like Object.prototype members are ordinary words', () => {
  const root = space({ wave: { constructor: 1 }, echo: { pulse: 1 } });
  const script = `import { SecondaryGraph } from ${JSON.stringify(new URL('../src/secondary.mjs', import.meta.url).href)};
    const [hit] = new SecondaryGraph(${JSON.stringify(root)}).bridge('wave', 'echo')['science--physics'];
    console.log(JSON.stringify([hit.shared_context, hit.cosine, hit.direct_context]));`;
  const out = spawnSync('node', ['--input-type=module', '-e', script], { encoding: 'utf8' });
  assert.equal(out.stdout, '[[],0,0]\n', out.stderr);
});

test('malformed input is one line, not a stack trace', () => {
  for (const stdin of ['[]', '{"rows":5}', '{"rows":[1]}', '{"words":[1]}']) {
    const r = run('rank.mjs', ['--no-secondary'], stdin);
    assert.equal(r.status, 1, stdin);
    assert.match(r.stderr, /^otherwise rank: [^\n]*\n$/);
  }
});

test('comment rows, dropped tensions and empty --anchors', () => {
  const rows = ['# c', '', 'm\tMECHANISM_BRIDGE\t\t', 't\tPROBLEM_TENSION\ta\tm', 'u\tPROBLEM_TENSION\ta\tm', 'v\tDOMAIN_VEHICLE\tb\tm'];
  const r = run('rank.mjs', ['--no-secondary', '--anchors', 't'], JSON.stringify({ rows, embeddings: ['u\t1,0', 't\t1,0', 'v\t0,1'] }));
  assert.equal(r.status, 0, r.stderr);
  assert.ok(r.stdout.startsWith('t\tv\t'));
  for (const value of ['', ',']) assert.equal(run('rank.mjs', ['--library', '--anchors', value, '--no-secondary'], '{}').status, 1);
});

test('$OTHERWISE_DATA is used alone, and without SWOW remoteness is unknown', () => {
  const data = temp();
  cpSync(at('../../data'), data, { recursive: true, filter: (src) => !src.endsWith('/swow') });
  const r = run('rank.mjs', [...LIB, '--swow', '--remote-weight', '0.25', '--no-secondary'], '{}', { OTHERWISE_DATA: data });
  assert.equal(r.status, 0, r.stderr);
  assert.match(r.stderr, /remoteness is unknown/);
  assert.ok(r.stdout.trim().split('\n').every((l) => !l.split('\t')[6]));
});

test('an idiom takes one slot whatever its capitalisation', async () => {
  const { synthesisContextFor } = await import('../engine/index.mjs');
  const idioms = ['Break the ice\tx\tm:0.9', 'break the ice\ty\tm:0.8', 'a\t\tm:0.7', 'b\t\tm:0.6', 'c\t\tm:0.5'].join('\n');
  const text = synthesisContextFor('CREATIVE_WRITING', 'm', '', '', '', idioms);
  assert.ok(text.endsWith('- m: "Break the ice" (x); "a"; "b"; "c"'), text);
});
