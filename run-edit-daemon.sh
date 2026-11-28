#!/bin/bash
cd "$(dirname "$0")" || exit 1
W=$HOME/dev/jmeter-wt/build-perf
git -C "$W" checkout -q -- .
python3 -I bench.py specs/edit-daemon.json
rc=$?
git -C "$W" checkout -q -- .
git -C "$W" status --short
exit $rc
