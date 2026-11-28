#!/bin/bash
# The guard must pass on the real sources and fail on an annotated Kotlin class outside the kapt modules.
cd "$(dirname "$0")" || exit 1
W=$HOME/dev/jmeter-wt/build-perf
git -C "$W" checkout -q -- . && git -C "$W" apply "$PWD/kapt-restrict-checked.patch" || exit 1
python3 -I bench.py specs/guard.json
python3 -I registrations.py "$W" | diff registrations-base.json - && echo "registrations identical"
grep -h -A4 'need kapt' runs/guard/main-annotated.log runs/guard/test-alias.log
git -C "$W" checkout -q -- .
rm -rf "$W"/src/components/src/{main,test}/kotlin/org/apache/jmeter/zz
git -C "$W" status --short
