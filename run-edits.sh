#!/bin/bash
# Incremental rebuilds on the unpatched sources with Kotlin in-process, then with the Kotlin daemon;
# --with-kapt also repeats the daemon run with the kapt change.
cd "$(dirname "$0")" || exit 1
R=$PWD
W=$HOME/dev/jmeter-wt/build-perf
git -C "$W" checkout -q -- .
python3 -I bench.py specs/edit-base.json
git -C "$W" checkout -q -- .
python3 -I bench.py specs/edit-daemon.json
[ "$1" = --with-kapt ] || { git -C "$W" checkout -q -- .; git -C "$W" status --short; exit 0; }
git -C "$W" checkout -q -- . && git -C "$W" apply "$R/kapt-restrict-checked.patch" || exit 1
python3 -I bench.py specs/edit-kapt.json
git -C "$W" checkout -q -- .
git -C "$W" status --short
