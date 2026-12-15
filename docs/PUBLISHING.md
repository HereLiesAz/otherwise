# Publishing

State on 2026-12-06: tag `v0.2.0` and a GitHub release exist; `@hereliesaz/otherwise`, `@hereliesaz/otherwise-data`, `otherwise-engine` and `otherwise-engine-data` return 404 on npm and PyPI. 0.2.0 was never published to a registry; the current version is 0.2.1. Check the registries before assuming otherwise. Every step below needs the owner's go-ahead, and publishing runs through the central `HereLiesAz/workflows` catalog (see `.github/workflow-request.yml`), never through local workflows.

| Artifact | Name | Workflow | Dry run |
| --- | --- | --- | --- |
| npm engine | `@hereliesaz/otherwise` | `node-package-publish` (central secret `NPM_AUTH_TOKEN`) | `node scripts/build-engine.mjs && (cd js && npm pack --dry-run)` |
| npm data | `@hereliesaz/otherwise-data` (SWOW included) | `node-package-publish` | `python3 scripts/build_data_packages.py && (cd dist/npm/otherwise-data && npm pack --dry-run)` |
| Kotlin | `com.hereliesaz:otherwise` | `maven-package-publish`, GitHub Packages and JitPack only (no Maven Central) | `gradle -p kotlin publishToMavenLocal` |
| PyPI engine | `otherwise-engine` (import `otherwise`) | `python-package-publish` (PyPI trusted publishing) | `cd python && python3 -m build` |
| PyPI data | `otherwise-engine-data` (SWOW included) | `python-package-publish` | `python3 scripts/build_data_packages.py`, then `python3 -m build` in each `dist/python/*` |
| Skill | `otherwise.skill` | `artifact-github-release` | `python3 scripts/build_skill.py` (committed to `dist/` by `build-dist.yml`) |
| `.azp` | see [AZP.md](AZP.md) | `azp-package-release`, `azp-sign-release` | pending |

## What needs the owner

- The npm scope `@hereliesaz` must belong to the owner's npm account (the name is free as of 2026-12-05). The central `NPM_AUTH_TOKEN` must be able to publish it.
- PyPI: `otherwise` is taken by an unrelated 2023 placeholder, so the engine is `otherwise-engine`. Publishing uses the central `python-package-publish` workflow with PyPI trusted publishing (no long-lived token). On pypi.org, register trusted publishers for `otherwise-engine` and `otherwise-engine-data` (pending publishers work for new projects; PyPI refuses two pending publishers with identical settings, so give one of them a blank environment): owner `HereLiesAz`, repository `workflows`, workflow `python-package-publish.yml`, environment `otherwise` (or blank).
- Release path: the three publish sources in `HereLiesAz/workflows` `docs/reviewed-sources/` are committed unchanged to `.github/workflows/`, the repo is synced, and a `v*` tag runs npm, PyPI and Kotlin publishing. `scripts/publish-npm.sh` skips versions already on the registry. `scripts/verify-fresh-install.sh` should pass first.
- Kotlin: JitPack needs no account, only a release tag. The Gradle project is in `kotlin/`, so the root `jitpack.yml` runs `cd kotlin && ./gradlew publishToMavenLocal` (without it JitPack stops with "No build file found"). The file must exist in the tagged commit. GitHub Packages needs the workflow's `GITHUB_TOKEN` with `packages: write`.
- Release order matters: data packages before the engine, since the engine hard-depends on them (npm `dependencies`, PyPI `dependencies`, Gradle `api(project(":otherwise-data"))`; publish `com.hereliesaz:otherwise-data` before `com.hereliesaz:otherwise`).
- The CC BY-NC-ND data is public once its package is published. Unpublishing does not recall copies.
