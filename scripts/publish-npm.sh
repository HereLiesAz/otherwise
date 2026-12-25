#!/usr/bin/env bash
# Publish the two npm packages in dependency order (data first), skipping versions already on the registry so a
# retry is safe. Run after: python3 scripts/build_data_packages.py && scripts/kotlin-check.sh && node scripts/build-engine.mjs
# Authentication comes from NODE_AUTH_TOKEN (set by the central node-package-publish workflow).
set -euo pipefail
cd "$(dirname "$0")/.."
# Nothing is uploaded unless the release tag matches every package version and the Python, CI and JS tests pass.
python3 scripts/release_gate.py --tests
# One wrapper: a failed publish (or a lookup that errored earlier) is re-checked against the registry, and a version that
# is there now counts as success, so a race or a transient error cannot skip the remaining package.
published() { npm view "$1@$2" version >/dev/null 2>&1; }
for dir in dist/npm/otherwise-data js; do
  name="$(node -p "require('./$dir/package.json').name")"
  version="$(node -p "require('./$dir/package.json').version")"
  if published "$name" "$version"; then
    echo "$name@$version already published; skipping"
    continue
  fi
  if [ -z "${NODE_AUTH_TOKEN:-}" ]; then
    echo "NODE_AUTH_TOKEN is empty: the run that publishes does not hold the npm secret; $name@$version not published" >&2
    exit 1
  fi
  if ! (cd "$dir" && npm publish --access public); then
    sleep 5
    if published "$name" "$version"; then
      echo "$name@$version is on the registry after a failed publish; treating as published"
      continue
    fi
    echo "publish of $name@$version failed" >&2
    exit 1
  fi
done
