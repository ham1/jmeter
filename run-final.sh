#!/bin/bash
# Full check with the Kotlin daemon, then test fork counts.
cd "$(dirname "$0")" || exit 1
R=$PWD
W=$HOME/dev/jmeter-wt/build-perf
git -C "$W" checkout -q -- .
python3 -I bench.py specs/full-daemon.json
git -C "$W" status --short > git-status-daemon.txt
rm -rf test-results-daemon; mkdir test-results-daemon
(cd "$W" && find src -path '*/build/test-results/*' -name '*.xml' -exec cp --parents -t "$R/test-results-daemon" {} +)
git -C "$W" checkout -q -- .
python3 -I bench.py specs/forks.json
git -C "$W" checkout -q -- .
git -C "$W" status --short
