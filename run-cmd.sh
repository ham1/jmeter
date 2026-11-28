#!/bin/bash
cd "$(dirname "$0")" || exit 1
W=$HOME/dev/jmeter-wt/build-perf
for v in cmd-after cmd-lean cmd-before; do
  git -C "$W" checkout -q -- .
  python3 -I bench.py "specs/$v.json"
done
git -C "$W" checkout -q -- .
git -C "$W" status --short
echo "kotlin daemons after --stop: $(cat kotlin-daemons-after-stop.txt)"
