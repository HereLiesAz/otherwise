import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { intentPlan } from '../engine/index.mjs';

const axes = ['tone\tdark|light', 'detail\tplain|rich'];
const options = ['base\ttone=light|detail=plain', 'a\ttone=dark|detail=plain', 'c\ttone=light|detail=rich', 'a2\ttone=dark|detail=plain', 'base2\ttone=light|detail=plain'];
const comparisons = ['dark\tbase\ta\tyes', 'detail\tbase\tc\tyes', 'dark2\ta2\tbase2\tyes'];
const events = ['1\tBASELINE\tbase\t', '2\tDISSATISFIED\tbase\t', '3\tSHOW\tdark\t', '4\tVOTE\tdark\tB'];
const expected = ['STATE\tbase\topen\tEXPLORE\t', 'AXIS\tdetail\tUNKNOWN\t\t0', 'AXIS\ttone\tUNKNOWN\t\t0',
  'EVIDENCE\ttone\tdark\tlight\tdetail=plain\t1\t0', 'OUTCOME\tdark\tB\tCURRENT', 'NEXT\tdetail\tdetail\t188722\t0', 'NEXT\tdark2\ttone\t143156\t1'];

test('compiled engine and CLI match independent intent fixture', () => {
  assert.deepEqual(intentPlan(axes, options, comparisons, events), expected);
  const cli = fileURLToPath(new URL('../bin/otherwise.mjs', import.meta.url));
  const result = spawnSync(process.execPath, [cli, 'intent'], { input: JSON.stringify({ axes, options, comparisons, events }), encoding: 'utf8' });
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stdout, expected.join('\n') + '\n');
});
