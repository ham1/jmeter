#!/bin/bash
# Plain `./gradlew` compile and edit rebuilds (no `check`, which ran out of memory under the cap).
cd "$(dirname "$0")" || exit 1
W=$HOME/dev/jmeter-wt/build-perf
git -C "$W" checkout -q -- .
rm -rf "$HOME/dev/jmeter-wt/build-perf-home/caches/build-cache-1"
python3 -I bench.py specs/plain-edits.json
git -C "$W" checkout -q -- .
git -C "$W" status --short
