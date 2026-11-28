#!/bin/bash
# One setting at a time against the unpatched sources, bracketed by baseline runs to show drift.
cd "$(dirname "$0")" || exit 1
git -C "$HOME/dev/jmeter-wt/build-perf" checkout -q -- .
bench() { python3 -I bench.py "specs/$1.json"; }
keep() { rm -rf "runs/c-base-$1"; cp -a runs/c-base "runs/c-base-$1"; }
bench prep || exit 1
bench c-base; keep first
for v in c-workers3 c-workers4 c-workers8 c-noparallel c-heap768 c-heap2560 c-kotlindaemon c-errorprone cc-off cc-on buildcache; do
  bench "$v"
done
bench c-base; keep last
