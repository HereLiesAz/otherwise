# Publishing

Nothing is published yet. Every step below needs the owner's go-ahead, and publishing runs through the central `HereLiesAz/workflows` catalog (see `.github/workflow-request.yml`), never through local workflows.

| Artifact | Name | Workflow | Dry run |
| --- | --- | --- | --- |
| npm engine | `@hereliesaz/otherwise` | `node-package-publish` (central secret `NPM_AUTH_TOKEN`) | `node scripts/build-engine.mjs && (cd js && npm pack --dry-run)` |
| npm data | `@hereliesaz/otherwise-data`, `@hereliesaz/otherwise-data-swow` | `node-package-publish` | `python3 scripts/build_data_packages.py && (cd dist/npm/otherwise-data && npm pack --dry-run)` |
| Kotlin | `com.hereliesaz:otherwise` | `maven-package-publish`, GitHub Packages and JitPack only (no Maven Central) | `gradle -p kotlin publishToMavenLocal` |
| PyPI engine | `otherwise-engine` (import `otherwise`) | none in the catalog yet; request one | `cd python && python3 -m build` |
| PyPI data | `otherwise-engine-data`, `otherwise-engine-data-swow` | same request | `python3 scripts/build_data_packages.py`, then `python3 -m build` in each `dist/python/*` |
| Skill | `otherwise.skill` | `artifact-github-release` | `python3 scripts/build_skill.py` |
| `.azp` | see [AZP.md](AZP.md) | `azp-package-release`, `azp-sign-release` | pending |

## What needs the owner

- The npm scope `@hereliesaz` must belong to the owner's npm account (the name is free as of 2026-12-05). The central `NPM_AUTH_TOKEN` must be able to publish it.
- PyPI: `otherwise` is taken by an unrelated 2023 placeholder, so the engine is `otherwise-engine`. The central catalog has no PyPI secret. A new workflow request must name `PYPI_API_TOKEN` (authenticates to PyPI so the workflow can upload the distributions), or use PyPI trusted publishing instead.
- Kotlin: JitPack needs no account, only a release tag. GitHub Packages needs the workflow's `GITHUB_TOKEN` with `packages: write`.
- Release order matters: data packages before the engine, since the engine hard-depends on them (npm `dependencies`, PyPI `dependencies`, Gradle `api(project(":otherwise-data"))`; publish `com.hereliesaz:otherwise-data` before `com.hereliesaz:otherwise`).
- The CC BY-NC-ND data is public once its package is published. Unpublishing does not recall copies.
