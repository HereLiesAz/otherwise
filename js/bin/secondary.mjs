// bin/otherwise secondary: look up observed research evidence for terms, independent of ranking.
//   secondary DIR TERM [TERM ...] [--limit N]            per-field frequency, context and similar terms, as JSON
//   secondary DIR FIRST SECOND --bridge [--limit N]      context shared by two terms inside each field, as JSON
// DIR holds materialized graphs (research/corpora/derived); they carry noncommercial terms and are not bundled.
import { SecondaryGraph } from '../src/secondary.mjs';

const args = process.argv.slice(2);
const fail = (message) => { console.error(`otherwise secondary: ${message}`); process.exit(1); };
let limit = 5, bridge = false;
const positional = [];
for (let k = 0; k < args.length; k++) {
  if (args[k] === '--bridge') bridge = true;
  else if (args[k] === '--limit') { limit = Number(args[++k]); if (!Number.isInteger(limit) || limit < 0) fail('--limit needs a nonnegative integer'); }
  else positional.push(args[k]);
}
const [directory, ...terms] = positional;
if (!directory || !terms.length) fail('usage: secondary DIR TERM [TERM ...] [--bridge] [--limit N]');
try {
  const graph = new SecondaryGraph(directory);
  if (bridge && terms.length !== 2) fail('--bridge needs exactly two terms');
  const found = bridge ? graph.bridge(terms[0], terms[1], limit) : Object.fromEntries(terms.map((t) => [t, graph.evidence(t, limit)]));
  console.log(JSON.stringify(found, null, 2));
} catch (e) { fail(e.message); }
