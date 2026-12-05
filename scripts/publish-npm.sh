#!/usr/bin/env bash
# Publish the three npm packages in dependency order (data first), skipping versions already on the registry so a
# retry is safe. Run after: python3 scripts/build_data_packages.py && scripts/kotlin-check.sh && node scripts/build-engine.mjs
# Authentication comes from NODE_AUTH_TOKEN (set by the central node-package-publish workflow).
set -euo pipefail
cd "$(dirname "$0")/.."
for dir in dist/npm/otherwise-data dist/npm/otherwise-data-swow js; do
  name="$(node -p "require('./$dir/package.json').name")"
  version="$(node -p "require('./$dir/package.json').version")"
  if npm view "$name@$version" version >/dev/null 2>&1; then
    echo "$name@$version already published; skipping"
    continue
  fi
  (cd "$dir" && npm publish --access public)
done
