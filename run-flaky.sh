#!/bin/bash
# Is the TestSampleResult timing failure tied to the Kotlin daemon? Each setting gets its own fresh run.
cd "$(dirname "$0")" || exit 1
git -C "$HOME/dev/jmeter-wt/build-perf" checkout -q -- .
python3 -I bench.py specs/flaky-daemon.json
python3 -I bench.py specs/flaky-inprocess.json
for l in flaky-daemon flaky-inprocess; do
  echo "== $l"
  for i in 1 2 3 4 5 6 7 8; do
    sed 's/\x1b\[[0-9;]*m//g' "runs/$l/run-$i.log" | grep -hE 'AssertionFailedError|completed, .*Gradle Test Run' | cut -c1-190 | tr '\n' ' '
    echo
  done
done
