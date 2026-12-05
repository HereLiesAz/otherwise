// Package the otherwise skill as a signed-ready `.azp` (kind "skill").
//   python3 ../scripts/build_skill.py   # builds ../build/otherwise (the skill bundle: SKILL.md, engine, data, NOTICE, LICENSES)
//   npm install && npm run build        # -> ../dist/otherwise-<version>.azp
//
// The skill bundle is copied under skills/otherwise/ as the payload. Nothing is hand-listed: writeAzp()
// computes the integrity digests. NOTICE.md and LICENSES/ travel inside the package at
// skills/otherwise/, and the package LICENSE names every license that applies (data keeps its own terms).
import fs from "node:fs";
import path from "node:path";
import { writeAzp } from "@azphalt/azp";

const bundle = path.resolve("..", "build", "otherwise");
if (!fs.existsSync(path.join(bundle, "SKILL.md"))) {
  console.error("azp/build.js: ../build/otherwise is missing; run `python3 ../scripts/build_skill.py` first");
  process.exit(1);
}

const manifest = JSON.parse(fs.readFileSync("manifest.json", "utf-8"));

/** Collect every file under `dir` into `payload` under `prefix`, in sorted order, with forward slashes. */
function collect(dir, prefix, payload) {
  for (const name of fs.readdirSync(dir).sort()) {
    if (name.startsWith(".")) continue;
    const full = path.join(dir, name);
    const key = `${prefix}/${name}`;
    if (fs.statSync(full).isDirectory()) collect(full, key, payload);
    else payload[key] = fs.readFileSync(full);
  }
}

const payload = {};
collect(bundle, `skills/${manifest.skill.skills[0].id}`, payload);

const { azp } = writeAzp({ manifest, payload, license: fs.readFileSync("LICENSE", "utf-8") });
fs.mkdirSync("../dist", { recursive: true });
// dist/ keeps exactly one .azp: the current version's. An older version's file is dropped here so CI uploads one.
for (const old of fs.readdirSync("../dist")) {
  if (/^otherwise-.*\.azp$/.test(old)) fs.rmSync(path.join("../dist", old));
}
const out = `../dist/otherwise-${manifest.version}.azp`;
fs.writeFileSync(out, azp);
console.log(`Built ${out} (${azp.length} bytes, ${Object.keys(payload).length} payload files)`);
