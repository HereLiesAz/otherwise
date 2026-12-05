import test from 'node:test';
import assert from 'node:assert/strict';
import { associationHistory, rememberAssociation, selectAssociation, nextAssociation, parseRanked } from '../src/selection.mjs';
import { dataText } from '../src/data.mjs';

const rows = dataText('core/library.tsv').split('\n').filter((l) => l && !l.startsWith('#'));
const gap = (anchor, remote, observed = 0) => ({ anchor, remote, bridges: ['threshold'], novelty: 1.6, observed });

test('pair usage outranks preference; history credits only one record per core', () => {
  const used = gap('surge_then_lull', 'mast_seeding', 1);
  const fresh = gap('surge_then_lull', 'coral_bleaching');
  const history = rememberAssociation([], 'A rated premise.', used);
  assert.equal(selectAssociation([used, fresh], history, [{ core: 'A rated premise.', vote: 1 }], () => 0.9), fresh);
  assert.equal(rememberAssociation(history, 'A rated premise.', fresh).length, 1);
  assert.deepEqual(associationHistory(history, rows), history);
  assert.deepEqual(associationHistory([{ ...history[0], remote: 'unknown' }], rows), []);
  assert.deepEqual(associationHistory('nope', rows), []);
});

test('votes on earlier premises influence related concepts without removing exploration', () => {
  const a = gap('surge_then_lull', 'mast_seeding');
  const b = gap('bottleneck_jam', 'coral_bleaching');
  const history = rememberAssociation([], 'A completely different sentence.', a);
  const draws = (vote) => {
    let n = 13; const rng = () => { n = (Math.imul(n, 1664525) + 1013904223) >>> 0; return n / 4294967296; };
    return Array.from({ length: 4000 }, () => selectAssociation([a, b], history, vote ? [{ core: history[0].core, vote }] : [], rng)).filter((x) => x === a).length;
  };
  assert.ok(draws(1) > draws(0));
  assert.ok(draws(-1) < draws(0));
  assert.equal(selectAssociation([a, b], history, [{ core: history[0].core, vote: 1 }], () => 0.1), a);
  assert.equal(selectAssociation([a, b], history, [{ core: history[0].core, vote: 1 }], (() => { const seq = [0.1, 0.9]; return () => seq.shift(); })()), b);
  assert.throws(() => selectAssociation([], [], []), /No coherent graph association/);
});

test('nextAssociation passes observed pairs to the engine and never repeats a recorded pair', async () => {
  const previous = rememberAssociation([], 'Previous.', gap('surge_then_lull', 'mast_seeding'));
  const seen = [];
  const load = async () => ({
    rankAssociations(r, observations) { seen.push(observations); return ['surge_then_lull\tmast_seeding\t1.6\t1\tthreshold\t', 'surge_then_lull\tcoral_bleaching\t1.5\t0\tthreshold\t']; },
  });
  const next = await nextAssociation(rows, previous, [], () => 0.1, load);
  assert.deepEqual(seen[0], ['surge_then_lull\tmast_seeding']);
  assert.equal(next.remote, 'coral_bleaching');
  await assert.rejects(nextAssociation(rows, [], [], Math.random, async () => ({ rankAssociations: () => ['a\tb\tNaN\t0\tx\t'] })), /Invalid graph runtime response/);
});

test('parseRanked reads the optional cosine column', () => {
  assert.deepEqual(parseRanked(['a\tb\t1.5\t0\tx|y\t0.25'])[0], { anchor: 'a', remote: 'b', novelty: 1.5, observed: 0, bridges: ['x', 'y'], semanticDistance: 0.25 });
  assert.equal(parseRanked(['a\tb\t1.5\t0\tx\t'])[0].semanticDistance, null);
});
