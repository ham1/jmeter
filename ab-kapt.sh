#!/bin/bash
# kapt-restricted builds against the baseline (runs/full-base), on the same worktree.
cd "$(dirname "$0")" || exit 1
R=$PWD
W=$HOME/dev/jmeter-wt/build-perf
bench() { python3 -I bench.py "specs/$1.json"; }
patch_on() { git -C "$W" apply "$R/kapt-restrict.patch" && bench prep; }
patch_off() { git -C "$W" checkout -q -- . && bench prep; }
snapshot() {  # name
  python3 -I registrations.py "$W" > "registrations-$1.json"
  rm -rf "test-results-$1"; mkdir "test-results-$1"
  (cd "$W" && find src -path '*/build/test-results/*' -name '*.xml' -exec cp --parents -t "$R/test-results-$1" {} +)
}
git -C "$W" checkout -q -- .
# gate: no timing is worth taking if the generated registrations differ
patch_on || exit 1
bench c-kapt || exit 1
python3 -I registrations.py "$W" > registrations-kapt.json
diff registrations-base.json registrations-kapt.json || { echo "REGISTRATIONS DIFFER"; git -C "$W" checkout -q -- .; exit 1; }
echo "registrations identical"
bench full-kapt; snapshot kapt
patch_off || exit 1; bench c-base
git -C "$W" checkout -q -- .
