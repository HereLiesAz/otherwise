# .azp package for the azphalt store

Status: **not built.** The `.azp` manifest schema and the store submission steps are not available to this project, so no package has been guessed.

What the central workflows (`HereLiesAz/workflows`) show about the pipeline:

- A repository builds its `.azp` packages with `npm run build`; `azp-package-release` then publishes every file matching the profile's `packages_glob` (default `*.azp`) to a tagged GitHub Release.
- `azp-sign-release` signs each released `.azp` with `signAzp` from `@azphalt/azp`, using the central `AZP_PRIVATE_KEY`.
- The store catalog is built from pinned extension repositories (`azphalt-registry-sync`), which use the central `AZPHALT_PACKAGE_SIGNING_KEY`.

What is needed from the owner: access to `HereLiesAz/azphalt` (its package docs and manifest schema), or a sample `.azp` and the store's submission guide. Then this directory gets the package source (manifest, entry points, bundled data) and an `npm run build` that emits `otherwise.azp`.

Constraint to settle first: a store package redistributes the bundled data. If the store is public or commercial, the SWOW graph (CC BY-NC-ND 3.0, non-commercial) is a problem for the store listing itself. See [DATASETS.md](DATASETS.md); the owner decides whether the `.azp` carries SWOW.
