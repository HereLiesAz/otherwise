# Source of truth and sync

**This repository is the source of the engine** (decided by the owner, 2026-12-05). Kotlin is the single implementation; everything else is derived or held to it by tests.

~~~
kotlin/ (source) --compile--> js/engine (generated, gitignored; shipped in the npm package)
kotlin/ (source) --golden fixtures--> python/ (port) and js/ CLI parity
kotlin/ + js/ + data/ --scripts/build_skill.py--> dist/otherwise.skill (+ azp/ -> dist/otherwise-<version>.azp, committed by build-dist.yml)
data/ --scripts/build_data_packages.py--> npm and PyPI data packages
~~~

- Changing ranking, prompt text or data means changing `kotlin/` or `data/` here, regenerating the goldens in `tests/fixtures/` where the change is intended, and keeping Kotlin, JS and Python tests green.
- Python is a port: any Kotlin behavior change needs the matching Python change, and the parity tests fail otherwise.
- The skill and data packages are generated; never edit their output.

## Infinite Prompts

Infinite Prompts will later consume this repository (Gradle composite build or the published artifact for Kotlin, the npm package for the PWA). It keeps its own layer on top: the app's concept catalog and its encoder. The `IMAGE_PREMISE` mode, its instruction text and its meanings-only context rule exist here too (the instruction is byte-identical to the app's). Nothing in Infinite Prompts has been changed by this export; moving it onto `otherwise` needs a separate plan approved by the owner, including how its existing `IMAGE_PREMISE` code and goldens defer to this repository's.

Until then the two copies are independent and may drift. The shared goldens (`library-golden.tsv`, `swow-golden.tsv`, the prompt goldens) are the reference for checking that they still agree on shared behavior.
