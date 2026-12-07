// Replay an otherwise intent session from stdin JSON. No data files or model calls.
import { intentPlan } from '../engine/index.mjs';

try {
  let input = '';
  for await (const chunk of process.stdin) input += chunk;
  const session = JSON.parse(input);
  const keys = ['axes', 'options', 'comparisons', 'events'];
  if (!session || keys.some((key) => !Array.isArray(session[key]) || session[key].some((row) => typeof row !== 'string'))) {
    throw Error('Expected axes, options, comparisons and events arrays of strings');
  }
  console.log(intentPlan(...keys.map((key) => session[key])).join('\n'));
} catch (e) {
  console.error(`otherwise intent: ${e.message}`);
  process.exitCode = 1;
}
