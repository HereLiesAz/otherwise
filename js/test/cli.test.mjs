// Regression tests for the CLI scripts. Run: npm test
import { spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import assert from 'node:assert/strict';

const script = (name) => new URL(`../bin/${name}`, import.meta.url).pathname;
const run = (name, args = [], input = '') => spawnSync('node', [script(name), ...args], { input, encoding: 'utf8' });
// A checkout that has research/corpora/derived makes rank append an evidence section by default; these tests read the ranked rows only.
const rank = (input, args = []) => run('rank.mjs', args.includes('--secondary') ? args : [...args, '--no-secondary'], JSON.stringify(input));
const cols = (stdout) => stdout.replace(/\n$/, '').split('\n').map((l) => l.split('\t'));
const rows = [
  't1\tPROBLEM_TENSION\tsoftware\tqueue|latency',
  'v1\tDOMAIN_VEHICLE\tmedicine\tqueue',
  'v2\tDOMAIN_VEHICLE\tbeekeeping\tlatency|release',
];

// A bridge named but not declared is added, and every addition is listed.
const missing = rank({ rows });
assert.equal(missing.status, 0, missing.stderr);
assert.match(missing.stderr, /added 3 missing MECHANISM_BRIDGE row\(s\): queue, latency, release/);
assert.match(missing.stdout, /^t1\tv1\t/m);
const declared = rank({ rows: [...rows, 'queue\tMECHANISM_BRIDGE\t\t', 'latency\tMECHANISM_BRIDGE\t\t', 'release\tMECHANISM_BRIDGE\t\t'] });
assert.equal(declared.status, 0);
assert.equal(declared.stderr, '');
assert.equal(declared.stdout, missing.stdout);

// Validation errors come from the Kotlin parser and name the row.
const badRole = rank({ rows: ['x\tNOPE\t\t'] });
assert.equal(badRole.status, 1);
assert.match(badRole.stderr, /line 1.*role must be one of/);
assert.match(rank({ rows: ['a\tDOMAIN_VEHICLE\tx\t', 'a\tDOMAIN_VEHICLE\ty\t'] }).stderr, /duplicate id "a"/);

// Library merge and anchor scoping.
const lib = rank({ rows: [] }, ['--library', '--anchors', 'surge_then_lull']);
assert.equal(lib.status, 0, lib.stderr);
assert.ok(cols(lib.stdout).every((c) => c[0] === 'surge_then_lull' && c.length === 6));
assert.equal(rank({ rows: [] }, ['--library', '--anchors', 'no_such_tension']).status, 1);

// Bundled MiniLM vectors are on by default and add a cosine distance in [0, 2]; --no-vectors leaves the column empty.
assert.match(lib.stderr, /bundled vectors cover \d+ of \d+ concepts/);
assert.ok(cols(lib.stdout).every((c) => c[5] !== '' && Number(c[5]) >= 0 && Number(c[5]) <= 2));
const off = rank({ rows: [] }, ['--library', '--anchors', 'surge_then_lull', '--no-vectors', '--no-word-vectors']);
assert.equal(off.status, 0, off.stderr);
assert.ok(off.stdout.trim());
assert.ok(cols(off.stdout).every((c) => c[5] === ''));
assert.equal(rank({ rows: [] }, ['--library', '--anchors', 'surge_then_lull', '--vectors']).stdout, lib.stdout);
assert.equal(rank({ rows: [], embeddings: ['ghost\t1,0'] }, ['--library']).status, 1);
// Supplied vectors of another dimension than the bundled ones: the bundled append is skipped, not an error.
const mixed = rank({ rows: [], embeddings: ['surge_then_lull\t1,0'] }, ['--library', '--anchors', 'surge_then_lull', '--no-word-vectors']);
assert.equal(mixed.status, 0, mixed.stderr);
assert.match(mixed.stderr, /using the supplied embeddings only/);
assert.ok(mixed.stdout.trim());

// Association columns, and a positive remote weight raises novelty only where a cost exists.
const swow = cols(rank({ rows: [] }, ['--library', '--anchors', 'surge_then_lull', '--swow']).stdout);
assert.ok(swow.every((c) => c.length === 8 && Number(c[6]) >= 1 && Number(c[7]) > 0));
const weighted = cols(rank({ rows: [] }, ['--library', '--anchors', 'surge_then_lull', '--remote-weight', '0.25']).stdout);
assert.ok(weighted.every((c) => c.length === 6));
const plain = cols(lib.stdout);
const base = new Map(plain.map((c) => [c[1], Number(c[2])]));
assert.ok(weighted.every((c) => Number(c[2]) >= base.get(c[1]) - 1e-9 && Number(c[2]) <= base.get(c[1]) + 0.25 + 1e-9));
assert.ok(weighted.some((c) => Number(c[2]) > base.get(c[1])));
assert.equal(rank({ rows: [] }, ['--remote-weight', '-1']).status, 1);

// History and selection.
const dir = mkdtempSync(join(tmpdir(), 'otherwise-'));
const history = join(dir, 'history.json');
const ratings = join(dir, 'ratings.json');
const first = JSON.parse(run('select.mjs', ['pick', '--seed', '7'], lib.stdout).stdout);
assert.equal(first.anchor, 'surge_then_lull');
assert.equal(run('select.mjs', ['record', '--history', history, '--core', 'A premise.', '--anchor', first.anchor, '--remote', first.remote, '--bridges', first.bridges.join('|')]).status, 0);
const again = cols(rank({ rows: [] }, ['--library', '--anchors', 'surge_then_lull', '--history', history]).stdout);
assert.equal(Number(again.find((c) => c[1] === first.remote)[3]), 1);
for (let seed = 0; seed < 25; seed++) {
  const next = JSON.parse(run('select.mjs', ['pick', '--seed', String(seed), '--history', history], again.map((c) => c.join('\t')).join('\n')).stdout);
  assert.notEqual(next.remote, first.remote, 'a used pair must not be picked while unused pairs remain');
}
assert.deepEqual(run('select.mjs', ['pick', '--seed', '3'], lib.stdout).stdout, run('select.mjs', ['pick', '--seed', '3'], lib.stdout).stdout);
assert.equal(JSON.parse(readFileSync(history, 'utf8')).length, 1);
run('select.mjs', ['vote', '--ratings', ratings, '--core', 'A premise.', '--vote', '1']);
assert.deepEqual(JSON.parse(readFileSync(ratings, 'utf8')), [{ core: 'A premise.', vote: 1 }]);
run('select.mjs', ['vote', '--ratings', ratings, '--core', 'A premise.', '--vote', '0']);
assert.deepEqual(JSON.parse(readFileSync(ratings, 'utf8')), []);
assert.equal(run('select.mjs', ['pick'], 'not ranked output').status, 1);
writeFileSync(join(dir, 'bad.json'), '{}');
assert.equal(run('select.mjs', ['pick', '--history', join(dir, 'bad.json')], lib.stdout).status, 1);

// Prompts: meanings for every mode, words for the three text modes, idioms only for the writing modes.
const prompt = (mode, bridges = 'friction|threshold') => run('rank.mjs', ['--prompt', mode, 'surge_then_lull', 'mast_seeding', bridges]).stdout;
assert.match(prompt('PROBLEM_SOLVING'), /Mechanism meanings:\n- friction: /);
// Image premises get the meanings only, byte for byte what the Kotlin and Python goldens say.
const image = run('rank.mjs', ['--prompt', 'IMAGE_PREMISE', 'surge_then_lull', 'mast_seeding', 'buffering|synchronization|threshold']);
assert.equal(image.status, 0);
assert.equal(image.stdout, readFileSync(new URL('../../tests/fixtures/prompt-image-premise-golden.txt', import.meta.url), 'utf8'));
assert.doesNotMatch(image.stdout, /Lexical material|Idioms/);
const writing = prompt('CREATIVE_WRITING');
assert.match(writing, /Lexical material \(WordNet, VerbNet/);
assert.match(writing, /Idioms \(IdiomKB/);
assert.doesNotMatch(prompt('PROBLEM_SOLVING'), /Idioms/);
assert.equal(run('rank.mjs', ['--prompt', 'NOPE', 'a', 'b']).status, 1);

// Word vectors are on by default, --no-word-vectors restores the MiniLM-only distances, and the output matches the goldens recorded from the Python engine.
const wvRank = lib;
const noWv = rank({ rows: [] }, ['--library', '--anchors', 'surge_then_lull', '--no-word-vectors']);
assert.equal(noWv.status, 0, noWv.stderr);
assert.equal(cols(noWv.stdout).length, cols(wvRank.stdout).length);
assert.notDeepEqual(cols(noWv.stdout).map((c) => c[5]), cols(wvRank.stdout).map((c) => c[5]));
assert.equal(rank({ rows: [] }, ['--library', '--anchors', 'surge_then_lull', '--word-vectors']).stdout, wvRank.stdout);
const goldenRanks = readFileSync(new URL('../../tests/fixtures/word-vectors-ranking-golden.tsv', import.meta.url), 'utf8').split('\n').filter((l) => l && !l.startsWith('#')).map((l) => l.split('\t')).filter((g) => g[0] === 'surge_then_lull');
cols(wvRank.stdout).slice(0, goldenRanks.length).forEach((c, k) => {
  assert.equal(c[1], goldenRanks[k][1]);
  assert.ok(Math.abs(Number(c[2]) - Number(goldenRanks[k][2])) < 1e-9);
  assert.ok(Math.abs(Number(c[5]) - Number(goldenRanks[k][3])) < 1e-9);
});
// With a remote weight SWOW counts once: the bonus is the residual recorded in the golden.
const remote = rank({ rows: [] }, ['--library', '--anchors', 'surge_then_lull,bottleneck_jam,runaway_growth', '--remote-weight', '0.25']);
assert.equal(remote.status, 0, remote.stderr);
const goldenRemote = readFileSync(new URL('../../tests/fixtures/word-vectors-remote-golden.tsv', import.meta.url), 'utf8').split('\n').filter((l) => l && !l.startsWith('#')).map((l) => l.split('\t'));
for (const anchor of new Set(goldenRemote.map((g) => g[0]))) {
  const got = cols(remote.stdout).filter((c) => c[0] === anchor);
  goldenRemote.filter((g) => g[0] === anchor).forEach((g, k) => {
    assert.equal(got[k][1], g[1]);
    assert.ok(Math.abs(Number(got[k][2]) - Number(g[2])) < 1e-9, `${anchor} ${g[1]}`);
  });
}

// Association queries accept library concept ids as well as words.
const chain = run('swowgraph.mjs', ['path', 'bundled', 'surge_then_lull', 'mast_seeding']).stdout;
assert.match(chain, /^wave\tforest\thops \d+\tcost [\d.]+\twave > /);
assert.match(run('swowgraph.mjs', ['near', 'bundled', 'forest', '3']).stdout, /^\S+\t0\.\d+/);

console.log('cli.test.mjs: ok');
