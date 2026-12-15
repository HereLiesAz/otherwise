# .azp package for the azphalt store

Status: **built; the store already lists an earlier version.** `azp/` holds the package source. `HereLiesAz/azphalt` has `submissions/com.hereliesaz.azphalt.otherwise` at version 0.1.1 (checked 2026-12-15); updating it to the current skill is a pull request to that repository (the manifest version and the rebuilt skill files), which CI packages and validates and a maintainer reviews. The registry sync signs the result with the store's key.

~~~sh
python3 scripts/build_skill.py      # assembles build/otherwise
cd azp && npm install && npm run build && npm run verify
~~~

`build.js` writes `otherwise-<version>.azp` with `writeAzp` from `@azphalt/azp` (a ZIP: `manifest.json` with file digests, `LICENSE`, and the skill at `skills/otherwise/`). `verify.js` runs `verifyAzp` and asserts the package carries the SWOW graph, the idioms, NOTICE.md, the three Creative Commons texts and the engine.

The package ships SWOW (CC BY-NC-ND 3.0, non-commercial) and IdiomKB (unlicensed) by the owner's decision of 2026-12-05; the manifest license is an SPDX expression listing all of them. See [DATASETS.md](DATASETS.md).

Pipeline (`HereLiesAz/workflows`): `azp-package-release` publishes `*.azp` to a tagged GitHub Release; `azp-sign-release` signs it with the central key. Store submission (a PR to `HereLiesAz/azphalt`) waits for the owner's go-ahead.

## Seed pack

`azp/seed/` holds a second, separate package: 13 system archetypes (typed `MECHANISM_BRIDGE` rows plus one-line definitions) and 40 rhetorical devices, as plain TSV in the engine's own formats (`ConceptRows.parse`, `PromptContext(definitions = ...)`, and an id is a valid `rhetoricalDevice`). It is authored by this project under MIT; archetype names follow Senge (1990) and Meadows (2008), no third-party text. `azp/seed/README.md` is the file table.

~~~sh
cd azp && npm ci && node build-seed.js          # ../build/otherwise-seed-<version>.azp, verified with verifyAzp, byte-identical on rebuild
~~~

Kind `asset`, id `com.hereliesaz.azphalt.otherwise-seed`, version `0.1.0`, license MIT. It is not part of `dist/`, the skill package or the data packages, and is not signed, published or submitted: those steps wait for Az. `SeedPackTest` checks that the rows parse, every archetype has a definition, no id collides with the library, and every device works as the rhetorical device.

