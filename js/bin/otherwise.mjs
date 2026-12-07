#!/usr/bin/env node
// otherwise <rank|select|swow|assoc|intent|secondary> ...: dispatches to the scripts beside this file.
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const commands = { rank: 'rank.mjs', select: 'select.mjs', swow: 'swowgraph.mjs', assoc: 'assoc.mjs', intent: 'intent.mjs', secondary: 'secondary.mjs' };
const [name, ...rest] = process.argv.slice(2);
if (!commands[name]) {
  console.error(`usage: otherwise <${Object.keys(commands).join('|')}> [args]   (see the README for each command)`);
  process.exit(name === undefined || name === '--help' ? 0 : 1);
}
const run = spawnSync(process.execPath, [fileURLToPath(new URL(commands[name], import.meta.url)), ...rest], { stdio: 'inherit' });
process.exit(run.status ?? 1);
