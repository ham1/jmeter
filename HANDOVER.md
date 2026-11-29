# JMeter build performance: handover (28 Nov 2026)

Task: make local JMeter builds faster and lighter on memory; measure each phase and setting, and
recommend one edit-test command and one full-check command. Results: `REPORT.md` (commit 106d90c61).

The measurements are finished and nothing is running. They were all taken on a Linux
laptop (4 cores / 8 threads, 7.5 GB RAM, 2 GB swap, Gradle 9.2.1, JDK 21).

## What carries over to a bigger machine

- Do not pass `-Pkotlin.compiler.execution.strategy=in-process`. It disables Kotlin incremental
  compilation.
- The recommended `--max-workers=2`, 1.5 GB heap and `-PenableErrorprone=false` were chosen for a
  7.5 GB machine. Do not assume they suit a bigger one: start with plain `./gradlew` and measure.
- Timings, memory peaks and the memory cap are specific to the old laptop.
- Not measured anywhere: 4 or 8 workers with the Kotlin daemon, Error Prone on its own with the
  daemon, single test classes with plain `./gradlew`, the `performance` power profile, swap and zram.

## Related branches on this fork

| Branch | State |
|---|---|
| `fix-6625-empty-transaction-sample` | Separate bug fix |
| `fix-flaky-timing-tests` | Fixes flaky timing tests, including `TestSampleResult` and `HttpRequestInterruptTest`. Made outside this task; not measured here |
| `kapt-only-where-needed` | Deleted 2026-11-29 (was commit 4a1553566, no PR); abandoned, see below |

## Possible PRs

1. Flaky `TestSampleResult`: a fix is on `fix-flaky-timing-tests`.
2. `TestCacheManager*` tests spend most of their time waiting. Candidate: `@Isolated` on
   `JMeterTestCase`; needs investigation.
3. `BatchTest` declares no outputs, so batch tests always rerun. Discuss first: every input must be
   declared.
4. Test forks: 12 to 14% saving, within noise. Measure more first.

## kapt change: abandoned

It does not speed up CI, so no PR is planned.
It saved about 70 s of clean compile with in-process Kotlin; the saving with the daemon is unmeasured.
CI run 46166765123 passed apart from one macOS `HttpRequestInterruptTest` timing failure.
If revived: `tasks.matching { it.name == "kaptKotlin" }` in `build-logic.dokka-javadoc.gradle.kts`
realises every task; `tasks.named { it == "kaptKotlin" }` should avoid that (untested).

## Not in this branch

Raw logs, profiles, samples and test result XML.

## Rerunning the measurements

- `python3 -I bench.py specs/<name>.json` does one capped, sampled run into `runs/<label>/`;
  `report.py` summarises runs; `*specs.py` generate the specs; `run-*.sh` are the batches.
- Before running: `bench.py` and `cmd-specs.py` hardcode the JDK path
  `~/.gradle/jdks/eclipse_adoptium-21-amd64-linux.2`, and the scripts expect the worktree layout
  `~/dev/jmeter-wt/{build-perf,build-perf-home}`. Caps in the specs are sized for 7.5 GB.
- The harness needs Linux with cgroup v2 and `systemd-run --user`.
- `style` rewrites files: run `git checkout -- .` in the measurement worktree afterwards.
- Do not use `pgrep -f` in a wait loop: it matches the waiting shell itself.
