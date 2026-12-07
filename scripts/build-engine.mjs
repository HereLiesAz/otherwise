// Copy the compiled Kotlin/JS engine into js/engine/ (run after `gradle -p kotlin compileProductionExecutableKotlinJs`).
import { cpSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const out = join(root, 'kotlin', 'build', 'compileSync', 'js', 'main', 'productionExecutable', 'kotlin');
const dest = join(root, 'js', 'engine');
const files = readdirSync(out).filter((f) => f.endsWith('.mjs') || f.endsWith('.js'));
const entry = files.find((f) => { const t = readFileSync(join(out, f), 'utf8'); return t.includes('rankAssociations') && t.includes('synthesisPromptWithContext'); });
if (!entry) throw new Error(`no compiled engine found in ${out}; run gradle first`);
rmSync(dest, { recursive: true, force: true });
mkdirSync(dest, { recursive: true });
for (const f of files) cpSync(join(out, f), join(dest, f));
writeFileSync(join(dest, 'index.mjs'), `export { rankAssociations, synthesisInstructionFor, synthesisPromptFor, parseConceptRows, synthesisContextFor, synthesisPromptWithContext, AssociationIndex, WordVectorIndex, intentPlan } from "./${entry}";\n`);
console.log(`engine: ${files.length} file(s) from ${entry}`);
