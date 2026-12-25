// Regression tests for secondary research evidence (src/secondary.mjs, bin/secondary.mjs, rank --secondary). Run: npm test
import { spawnSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { SecondaryGraph, normalize, termsFor } from '../src/secondary.mjs';

const space = (root, collection, field, kind, vectors) => {
  const dir = join(root, collection, field);
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(root, collection, 'graph-manifest.json'), JSON.stringify({ record_kind: kind }));
  const names = Object.keys(vectors).sort();
  writeFileSync(join(dir, 'nodes.tsv'), `term\tdocument_frequency\tbalanced_rate\n${names.map((t) => `${t}\t3\t0.25000000\n`).join('')}`);
  writeFileSync(join(dir, 'vectors.jsonl'), names.map((t) => `${JSON.stringify({ term: t, context: vectors[t] })}\n`).join(''));
};
const fixture = () => {
  const root = mkdtempSync(join(tmpdir(), 'secondary-'));
  space(root, 'papers', 'science--physics', 'title', { wave: { pulse: 0.8, field: 0.6 }, echo: { pulse: 0.6, field: 0.8 }, rock: { stone: 1 } });
  space(root, 'essays', 'science--physics', 'full_text', { wave: { pulse: 1 }, echo: { pulse: 1 } });
  space(root, 'music', 'creative--music', 'title', { wave: { beat: 1 }, echo: { beat: 1 } });
  space(root, 'bench', 'benchmark--crossbee', 'title', { wave: { x: 1 }, echo: { x: 1 } });
  return root;
};
const node = (args, input = '') => spawnSync('node', args, { input, encoding: 'utf8' });
const bin = (name) => new URL(`../bin/${name}`, import.meta.url).pathname;

test('benchmark fields are excluded; every other field is its own space', () => {
  const g = new SecondaryGraph(fixture());
  assert.deepEqual(g.fields(), ['creative--music', 'science--physics']);
  assert.equal(g.evidence('wave')['science--physics'].length, 2);
});

test('evidence normalizes the term and caps each field at the limit', () => {
  const g = new SecondaryGraph(fixture());
  const hit = g.evidence('  WAVE! ', 1)['science--physics'][0];
  assert.equal(hit.term, 'wave');
  assert.equal(hit.document_frequency, 3);
  assert.equal(hit.balanced_rate, 0.25);
  assert.equal(hit.context.length, 1);
  assert.deepEqual(hit.similar.map((s) => s.term), ['echo']);
  assert.deepEqual(g.evidence('absent'), {});
  assert.throws(() => g.evidence('wave', -1), RangeError);
});

test('bridge compares only inside one space and ties sort by term', () => {
  const g = new SecondaryGraph(fixture());
  const paper = g.bridge('wave', 'echo')['science--physics'].find((b) => b.record_kind === 'title');
  assert.ok(paper);
  assert.deepEqual(paper.shared_context.map((c) => c.term), ['field', 'pulse']);
  assert.deepEqual(g.bridge('wave', 'rock')['science--physics'].map((b) => b.cosine), [0]);
  assert.deepEqual(g.bridge('wave', 'wave'), {});
});

test('missing or empty directories fail with a clear message', () => {
  assert.throws(() => new SecondaryGraph('/no/such/dir'), /not found/);
  assert.throws(() => new SecondaryGraph(mkdtempSync(join(tmpdir(), 'empty-'))), /no materialized graphs/);
});

test('termsFor tries the SWOW word, then the spelled-out id, without duplicates', () => {
  assert.deepEqual(termsFor('surge_then_lull', new Map([['surge_then_lull', 'Tide']])), ['tide', 'surge then lull']);
  assert.deepEqual(termsFor('wave', new Map([['wave', 'Wave']])), ['wave']);
  assert.equal(normalize('A-b  c'), 'a b c');
});

test('secondary command prints JSON and validates its arguments', () => {
  const root = fixture();
  const found = JSON.parse(node([bin('secondary.mjs'), root, 'wave', '--limit', '2']).stdout);
  assert.ok(found.wave['science--physics']);
  const bridged = JSON.parse(node([bin('secondary.mjs'), root, 'wave', 'echo', '--bridge']).stdout);
  assert.ok(bridged['creative--music']);
  assert.equal(node([bin('secondary.mjs'), root, 'wave', '--bridge']).status, 1);
  assert.equal(node([bin('secondary.mjs'), root, 'wave', '--limit', 'x']).status, 1);
  assert.equal(node([bin('otherwise.mjs'), 'secondary', root, 'wave']).status, 0);
});

test('rank returns evidence as a second section; the ranked rows are unchanged', () => {
  const root = fixture();
  const input = JSON.stringify({ rows: ['t1\tPROBLEM_TENSION\tsoftware\tqueue', 'v1\tDOMAIN_VEHICLE\tmedicine\tqueue', 'queue\tMECHANISM_BRIDGE\t\t'], words: { t1: 'wave', v1: 'echo' } });
  const plain = node([bin('rank.mjs'), '--no-secondary'], input);
  assert.ok(!plain.stdout.includes('#evidence'));
  const file = join(mkdtempSync(join(tmpdir(), 'out-')), 'evidence.json');
  const withEvidence = node([bin('rank.mjs'), '--secondary', root, '--secondary-json', file], input);
  assert.equal(withEvidence.status, 0, withEvidence.stderr);
  const [ranked, section] = withEvidence.stdout.split('\n#evidence\n');
  assert.equal(`${ranked}\n`, plain.stdout);
  const pairs = section.trim().split('\n').map((l) => JSON.parse(l));
  assert.deepEqual(pairs, JSON.parse(readFileSync(file, 'utf8')));
  const [pair] = pairs;
  assert.deepEqual([pair.anchor, pair.remote], ['t1', 'v1']);
  assert.ok(pair.bridge['science--physics']);
  assert.ok(pair.anchor_evidence.wave['science--physics']);
  assert.equal(node([bin('rank.mjs'), '--no-secondary', '--secondary-json', file], input).status, 1);
});

test('rank finds the repository evidence with no flag at all', () => {
  const input = JSON.stringify({ rows: ['t1\tPROBLEM_TENSION\tsoftware\tqueue', 'v1\tDOMAIN_VEHICLE\tmedicine\tqueue', 'queue\tMECHANISM_BRIDGE\t\t'], words: { t1: 'wave', v1: 'echo' } });
  const out = node([bin('rank.mjs')], input);
  assert.equal(out.status, 0, out.stderr);
  assert.ok(out.stdout.includes('\n#evidence\n'));
});

test('a run listed in derived-superseded.txt is not loaded beside its replacement', () => {
  const base = mkdtempSync(join(tmpdir(), 'superseded-'));
  const derived = join(base, 'derived');
  space(derived, 'run-r1', 'science--physics', 'title', { wave: { old: 1 } });
  space(derived, 'run-r2', 'science--physics', 'title', { wave: { new: 1 } });
  writeFileSync(join(base, 'derived-superseded.txt'), '# retired\nrun-r1\n');
  const names = (g) => g.spaces.map((s) => s.collection).sort();
  assert.deepEqual(names(new SecondaryGraph(derived)), ['run-r2']);
  assert.deepEqual(names(new SecondaryGraph(derived, undefined, [])), ['run-r1', 'run-r2']);
});
