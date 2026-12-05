// Verify the built .azp with the reference verifier and assert the otherwise-specific contents:
// the engine, SWOW, idioms, NOTICE and the license texts all travel inside the package.
//   npm run verify
import fs from "node:fs";
import { verifyAzp, readAzp } from "@azphalt/azp";

const file = fs.readdirSync(".").find((f) => f.endsWith(".azp"));
if (!file) { console.error("verify: no .azp here; run npm run build"); process.exit(1); }
const bytes = fs.readFileSync(file);
const result = verifyAzp(new Uint8Array(bytes));
if (!result.ok) { console.error("verify: verifyAzp failed:\n" + result.errors.join("\n")); process.exit(1); }

const { manifest } = readAzp(new Uint8Array(bytes));
const files = Object.keys(manifest.files);
const need = [
  "skills/otherwise/SKILL.md", "skills/otherwise/NOTICE.md", "skills/otherwise/engine/index.mjs",
  "skills/otherwise/data/swow/edges.tsv", "skills/otherwise/data/idioms/idioms.tsv",
  "skills/otherwise/data/core/library.tsv", "skills/otherwise/data/norms/norms.tsv",
  "skills/otherwise/LICENSES/CC-BY-4.0.txt", "skills/otherwise/LICENSES/CC-BY-SA-4.0.txt", "skills/otherwise/LICENSES/CC-BY-NC-ND-3.0.txt",
];
const missing = need.filter((p) => !files.includes(p));
if (missing.length) { console.error("verify: missing from package:\n" + missing.join("\n")); process.exit(1); }
const mentionsImage = files.filter((p) => /image/i.test(p));
if (mentionsImage.length) { console.error("verify: unexpected image files:\n" + mentionsImage.join("\n")); process.exit(1); }
console.log(`verify: ${file} ok (${files.length} files, signed: ${result.signed})`);
