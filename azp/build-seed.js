// Package the seed pack (system archetypes, rhetorical devices) as an `.azp` of kind "asset", then verify it.
//   npm install && node build-seed.js [OUT_FILE]    # default ../build/otherwise-seed-<version>.azp (not tracked)
// Nothing is signed here; signing and publishing are separate, owner-approved steps (docs/AZP.md).
import fs from "node:fs";
import path from "node:path";
import { writeAzp, verifyAzp, readAzp } from "@azphalt/azp";

const manifest = JSON.parse(fs.readFileSync("seed-manifest.json", "utf-8"));
const payload = {};
for (const name of fs.readdirSync("seed").sort()) payload[`seed/${name}`] = fs.readFileSync(path.join("seed", name));

// The package carries the MIT text of the repository's own license.
const license = fs.readFileSync("../LICENSE", "utf-8");
const { azp } = writeAzp({ manifest, payload, license });

const result = verifyAzp(new Uint8Array(azp));
if (!result.ok) { console.error("build-seed: verifyAzp failed:\n" + result.errors.join("\n")); process.exit(1); }
const files = Object.keys(readAzp(new Uint8Array(azp)).manifest.files);
const missing = manifest.assets.map((a) => a.path).filter((p) => !files.includes(p));
if (missing.length) { console.error("build-seed: missing from package:\n" + missing.join("\n")); process.exit(1); }

const out = process.argv[2] || `../build/otherwise-seed-${manifest.version}.azp`;
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, azp);
console.log(`Built ${out} (${azp.length} bytes, ${files.length} files, signed: ${result.signed})`);
