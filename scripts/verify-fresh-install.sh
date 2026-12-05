#!/usr/bin/env bash
# Prove that a fresh install of each distribution runs the SWOW and idiom paths with no repository checkout and no
# OTHERWISE_DATA: packs the packages locally, installs them into empty projects, and exercises both paths.
# Needs: node/npm, python3 with `build` (pip install build), and scripts/kotlin-check.sh output for the engine.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
unset OTHERWISE_DATA

python3 "$root/scripts/build_data_packages.py" >/dev/null
node "$root/scripts/build-engine.mjs" >/dev/null

echo "== npm"
mkdir "$work/tgz" "$work/npm-app"
for d in "$root"/dist/npm/otherwise-data "$root"/dist/npm/otherwise-data-swow "$root"/js; do
  (cd "$d" && npm pack --pack-destination "$work/tgz" >/dev/null 2>&1)
done
cd "$work/npm-app"
cat > package.json <<JSON
{"name":"fresh","private":true,"type":"module","overrides":{
 "@hereliesaz/otherwise-data":"file:$(ls "$work"/tgz/hereliesaz-otherwise-data-0*.tgz)",
 "@hereliesaz/otherwise-data-swow":"file:$(ls "$work"/tgz/hereliesaz-otherwise-data-swow-*.tgz)"}}
JSON
npm install --no-audit --no-fund "$work"/tgz/hereliesaz-otherwise-0*.tgz >/dev/null
test -f node_modules/@hereliesaz/otherwise-data-swow/swow/edges.tsv
test -f node_modules/@hereliesaz/otherwise-data/idioms/idioms.tsv
echo '{}' | npx otherwise rank --library --anchors surge_then_lull --swow | head -1 | awk -F'\t' '{ if ($7 == "" || $8 == "") exit 1 }'
npx otherwise rank --prompt CREATIVE_WRITING surge_then_lull mast_seeding "friction|threshold" | grep -q '^Idioms (IdiomKB'
npx otherwise swow path bundled surge_then_lull mast_seeding | grep -q 'hops'
echo "npm ok"

echo "== python"
mkdir "$work/whl"
for d in "$root"/dist/python/otherwise-engine-data "$root"/dist/python/otherwise-engine-data-swow "$root"/python; do
  (cd "$d" && python3 -m build --wheel --outdir "$work/whl" >/dev/null 2>&1)
done
python3 -m venv "$work/venv"
"$work/venv/bin/pip" install -q --no-index --find-links "$work/whl" otherwise-engine
cd "$work"
echo '{}' | "$work/venv/bin/otherwise-engine" rank --library --anchors surge_then_lull --swow | head -1 | awk -F'\t' '{ if ($7 == "" || $8 == "") exit 1 }'
"$work/venv/bin/otherwise-engine" prompt CREATIVE_WRITING surge_then_lull mast_seeding "friction|threshold" | grep -q '^Idioms (IdiomKB'
echo "python ok"
echo "fresh installs ok"
