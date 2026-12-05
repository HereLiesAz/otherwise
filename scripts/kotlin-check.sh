#!/usr/bin/env bash
# Run the Kotlin tests and compile the JS and Wasm targets, retrying only transient Maven resolution failures (429/5xx).
set -u
cd "$(dirname "$0")/../kotlin"
log="$(mktemp)"
for i in 1 2 3 4 5 6; do
  if ./gradlew --no-daemon jvmTest compileProductionExecutableKotlinJs compileKotlinWasmJs >"$log" 2>&1; then
    cat "$log"; exit 0
  fi
  grep -qE 'status code (429|502|503|504)' "$log" || { cat "$log"; exit 1; }
  echo "transient dependency failure; retry $i in $((i * 20))s" >&2
  sleep $((i * 20))
done
cat "$log"; exit 1
