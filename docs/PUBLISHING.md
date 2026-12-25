# Publishing

State on 2026-12-25 (checked against the registries): npm has `@hereliesaz/otherwise` and `@hereliesaz/otherwise-data` at 0.6.0; PyPI has no `otherwise-engine` or `otherwise-engine-data` yet (the first Python publish failed with a 422 before the trusted publishers were registered; both are registered now). Every package file carries version 0.7.4, the next release. GitHub tags exist without a `v` (0.3.0, 0.4.0, 0.5.1, 0.7.3; the 0.5.1 and 2026-12-21 research snapshots are releases, see `research/corpora/snapshots/`) and with one (`v0.2.0`, `v0.6.0`, `v0.7.x`). The publish workflows trigger only on tags matching `v*`, so the release tag is `v0.7.4`; JitPack builds any tag. The store already lists the skill: `HereLiesAz/azphalt` has `submissions/com.hereliesaz.azphalt.otherwise` at version 0.1.1. Every step below needs the owner's go-ahead, and publishing runs through the central `HereLiesAz/workflows` catalog (see `.github/workflow-request.yml`), never through local workflows.

| Artifact | Name | Workflow | Dry run |
| --- | --- | --- | --- |
| npm engine | `@hereliesaz/otherwise` | `node-package-publish` (central secret `NPM_AUTH_TOKEN`) | `node scripts/build-engine.mjs && (cd js && npm pack --dry-run)` |
| npm data | `@hereliesaz/otherwise-data` (SWOW included) | `node-package-publish` | `python3 scripts/build_data_packages.py && (cd dist/npm/otherwise-data && npm pack --dry-run)` |
| Kotlin | `com.hereliesaz:otherwise` | `maven-package-publish`, GitHub Packages and JitPack only (no Maven Central) | `gradle -p kotlin publishToMavenLocal` |
| PyPI engine | `otherwise-engine` (import `otherwise`) | `python-package-publish` (PyPI trusted publishing) | `cd python && python3 -m build` |
| PyPI data | `otherwise-engine-data` (SWOW included) | `python-package-publish` | `python3 scripts/build_data_packages.py`, then `python3 -m build` in each `dist/python/*` |
| Skill | `otherwise.skill` | `artifact-github-release` | `python3 scripts/build_skill.py` (committed to `dist/` by `build-dist.yml`) |
| `.azp` (skill) | see [AZP.md](AZP.md) | `azp-package-release`, `azp-sign-release`; store update by pull request to `HereLiesAz/azphalt` (`submissions/com.hereliesaz.azphalt.otherwise`) | `python3 scripts/build_skill.py && (cd azp && npm ci && npm run build && npm run verify)` |
| `.azp` (seed pack) | see [AZP.md](AZP.md#seed-pack) | store submission as a new `submissions/` folder, kind `asset` | `cd azp && node build-seed.js` |

## What needs the owner

- The npm scope `@hereliesaz` must belong to the owner's npm account (the name is free as of 2026-12-05). The central `NPM_AUTH_TOKEN` must be able to publish it.
- PyPI: `otherwise` is taken by an unrelated 2023 placeholder, so the engine is `otherwise-engine`. Publishing uses the central `python-package-publish` workflow with PyPI trusted publishing (no long-lived token). On pypi.org, register trusted publishers for `otherwise-engine` and `otherwise-engine-data` (pending publishers work for new projects; PyPI refuses two pending publishers with identical settings, so give one of them a blank environment): owner `HereLiesAz`, repository `workflows`, workflow `python-package-publish.yml`, environment `otherwise` (or blank).
- Release path: the three publish sources in `HereLiesAz/workflows` `docs/reviewed-sources/` are committed unchanged to `.github/workflows/`, the repo is synced, and a `v*` tag (`v0.7.4`) runs npm, PyPI and Kotlin publishing. `scripts/publish-npm.sh` skips versions already on the registry. `scripts/verify-fresh-install.sh` should pass first.
- Kotlin: JitPack needs no account, only a release tag. The Gradle project is in `kotlin/`, so the root `jitpack.yml` runs `cd kotlin && ./gradlew publishToMavenLocal` (without it JitPack stops with "No build file found"). The file must exist in the tagged commit. GitHub Packages needs the workflow's `GITHUB_TOKEN` with `packages: write`.
- Release order matters: data packages before the engine, since the engine hard-depends on them (npm `dependencies`, PyPI `dependencies`, Gradle `api(project(":otherwise-data"))`; publish `com.hereliesaz:otherwise-data` before `com.hereliesaz:otherwise`).
- The CC BY-NC-ND data is public once its package is published. Unpublishing does not recall copies.
