# Local JMeter build performance (28 Nov 2026, commit 106d90c61)

## Summary

**Stop passing `-Pkotlin.compiler.execution.strategy=in-process`.** It turns off Kotlin incremental
compilation. Without it, Kotlin runs in its own daemon (the default):

| | In-process (before) | Kotlin daemon (after) |
|---|---|---|
| Recompile after a small edit | 30 s to 4 min | 6 to 17 s |
| Edit, then run one test class | 39 to 72 s | 12 to 13 s |
| Clean compile (`classes testClasses`) | 233 to 265 s (5 runs) | 87 to 90 s (4 runs) |
| `check` after `clean`, one command | 7 min 52 s | 5 min 24 s |

It is faster but **not lighter on memory**. A full `check` reached the 4.5 GB cap and used some swap
with either setting.

"Before" means the settings used at the start of this work. Plain `./gradlew` already uses the
Kotlin daemon, but see below: it was slower than the recommended command and needed more memory.

## Plain `./gradlew`, no options

Up to 8 workers, 768 MB Gradle heap, Error Prone on, build cache on (emptied first), Kotlin daemon, JDK 21.
Cap set just under free memory at the start: 5.2 GB plus 1.2 GB swap. One run.

| Step | Plain | Recommended command |
|---|---|---|
| `check` after `clean` | 501 s | 324 s |
| Peak build memory during that `check` | 5.1 GB | 4.4 GB |
| Lowest available memory on the laptop | 0.77 GB | 1.38 GB |
| First rebuild afterwards, with three small edits | 140 s | 23 s |
| No-change compile | 8 s | 6 s |
| Method body, `core` Java | 48 s | 8 to 9 s |
| Next edit: new public method in `SampleResult` | killed, out of memory | 16 to 17 s |

- The kernel killed the build at the cap (memory and swap both full). The laptop itself had not run out, but
  had little left, so whether an uncapped build would have survived is unknown.
- With Error Prone on, Java compiles in separate worker processes, which stayed at about 3 GB between builds.
  The recommended command had none during edits. This is the likely cause; Error Prone was not tested alone.
- Of the 48 s edit, `:src:core:compileJava` took 40 s.
- Under the 4.5 GB + 1 GB cap used elsewhere, plain `check` was killed after 1 min 55 s.
- Not like-for-like: caps differ and plain does more checking. Other edits and single test classes were not
  reached.
- Java 21 is now the default. The earlier default, Java 11, could not run the build.

## Recommended commands

Edit-test loop (change the module and test class in the last line):

```sh
./gradlew --max-workers=2 -PenableErrorprone=false \
  "-Dorg.gradle.jvmargs=-Xms256m -Xmx1536m -XX:MaxMetaspaceSize=768m" \
  :src:protocol:http:test --tests org.apache.jmeter.protocol.http.sampler.TestRedirects
```

To check that everything still compiles, use `classes testClasses` as the last line.

Full check before pushing:

```sh
./gradlew --max-workers=2 -PenableErrorprone=false \
  "-Dorg.gradle.jvmargs=-Xms256m -Xmx1536m -XX:MaxMetaspaceSize=768m" check
```

The timed runs also passed `--no-build-cache --no-configuration-cache` (and `--profile`; `--continue` for
`check`). Leaving the build cache on, the project default, was not timed with these commands.

On a machine with little memory:
- Never run two builds at once. Run `./gradlew --stop` when finished: it also ends the Kotlin daemon
  (tested once; the daemon held about 530 MB after a small compile, and up to about 1.5 GB during a full
  one).
- To cap memory, prefix `systemd-run --user --scope -p MemoryMax=4500M -p MemorySwapMax=1G`. Run
  `./gradlew --stop` first, because a daemon that is already running stays outside the new cap.

## Before and after, by phase

Each phase was a separate command in this order, sharing one daemon, so memory figures accumulate.

| Phase | Before | After | Peak build memory before / after |
|---|---|---|---|
| Configuration, new daemon | 26 s | 25 s | 0.9 / 1.0 GB |
| Configuration, running daemon | 6 s | 6 s | 1.1 / 1.2 GB |
| Compile, clean | 243 s | 87 s | 2.5 / 3.1 GB |
| `style` | 49 s | 34 s | 3.6 / 4.3 GB |
| `test` | 193 s | 187 s | 3.9 / 4.3 GB |
| Rest of `check` (mostly batch tests) | 172 s | 164 s | 3.2 / 3.9 GB |
| `check` again, nothing changed | 141 s | 141 s | 2.9 / 3.7 GB |

`check` as one command (phases overlap, so it is shorter than the sum):

| Variant | Time | Swap used by the build | Lowest free memory on the laptop |
|---|---|---|---|
| In-process, 1.5 GB heap | 472 s | 373 MB | 1.37 GB |
| Kotlin daemon, 1.5 GB heap | 324 s | 476 MB | 1.38 GB |
| Kotlin daemon, project's 768 MB heap | 323 s | 644 MB | 1.34 GB |

None thrashed (memory stall time 0.3 s in each). The before and after phase-by-phase runs passed the same
4,803 test cases (4,784 passed, 19 skipped).

## Edits in detail

Gradle daemon already running; compile edits timed twice each.

| Edit, then `classes testClasses` | In-process | Kotlin daemon |
|---|---|---|
| None | 10 s | 6 s |
| Method body, `core` Java (`SampleResult`) | 58 to 74 s | 8 to 9 s |
| New public method, `SampleResult` | 244 s | 16 to 17 s |
| Method body, HTTP (`HTTPSamplerBase`) | 30 to 31 s | 7 to 8 s |
| New public method, `HTTPSamplerBase` | 66 to 67 s | 8 to 9 s |
| Method body, `core` Kotlin | 53 to 55 s | 6 s |

## Is a targeted loop enough?

For everyday development, yes, with a full `check` before pushing (or left to CI).

- Recompiling dependents is now cheap: `classes testClasses` takes 6 to 17 s after the edits above.
- Running dependents' tests is only cheap for leaf modules. By build-file dependencies: `jorphan` has 16
  dependent modules, `core` 15, `components` 5, `functions` 1, `protocol/http` and `protocol/jdbc` none.
  After a `core` change, "affected plus dependents" is close to the whole `test` phase (about 3 min).
- A narrow loop misses other modules' tests, `dist-check`, batch tests and style checks. I did not measure
  how often that lets a breakage through.
- `check -x :src:dist-check:batchTests` removes all 33 batch tasks (confirmed by dry run, not timed).

## Where the time goes

- **Tests:** HTTP module 138 s of the 193 s phase. Slowest classes: three `TestCacheManager*` (about 28 s
  each, mostly sleeping), `TestClassFinder` (20 s), `TestHTTPHC5Features` (14 s),
  `TestHTTPSamplerParallelDownloads` (12 s).
- **Batch tests:** about 157 s of task time, run one at a time. Slowest: `batchJMS_TESTS` 32 s,
  `batchServerBatchTestLocal` 22 s. They declare no outputs, so they rerun every time.
- **Compile, in-process:** Kotlin compile and kapt stub generation were about 90% of task time. Slowest
  tasks: `:src:core:compileKotlin` 25 s, `:src:core:kaptGenerateStubsKotlin` 22 s.
- **`style`:** Checkstyle is the largest part; it also compiles the benchmark sources.

## Settings, one at a time

Clean compile, one run each unless said, **all with Kotlin in-process**. The same settings with the Kotlin
daemon were not tested. Baseline (2 workers, parallel, 1.5 GB heap) ranged from 233 to 265 s over 5 runs.

| Setting | Result |
|---|---|
| Error Prone on | **Worse:** 359 s, peak 3.8 GB |
| 8 workers | 210 s, possibly better, peak 3.0 GB |
| 4 workers | 228 s, not clearly different |
| 3 workers | 252 s, no difference |
| Parallel off | 237 s, no difference |
| Gradle heap 768 MB / 2.5 GB | 237 / 245 s, no difference |
| Build cache | Rebuild after `clean` 10 s instead of about 240 s; no cost to fill it. The project enables it already |
| Configuration cache | **Fails:** `autostyle` and `grgit` listeners and the `versionClass` task are incompatible |

Test processes (Kotlin daemon, `test` phase, needs an init script, one run each):

| Workers / test forks | Time |
|---|---|
| 2 / 1 | 194 s |
| 2 / 2 | 170 s |
| 4 / 1 | 193 s (1 failure in `TestHTTPHC5Features`) |
| 4 / 4 | 166 s |

Forks saved 12 to 14%, which is within the noise of single runs. Repeat before adopting: some JMeter
tests use fixed ports.

## Ideas that made no difference or are not worth it

- Changing the Gradle heap, turning parallel off, or 3 workers.
- The project's smaller heap with the Kotlin daemon: same time, no less memory.
- Limiting kapt to two modules. It saved about 70 s of clean compile with in-process Kotlin, but it is
  probably to be dropped because it does not speed up CI. With the daemon, stub generation is far smaller (about 50 s of task
  time against 200 s), so the saving is probably much less; not measured. The branch
  `kapt-only-where-needed` (commit 4a1553566) was deleted on 2026-11-29.

## The laptop

- On mains, `balanced` profile for all comparisons. On battery, clocks were about 1.8 GHz against about
  2.5 GHz (seen in one unrelated cold run, so no like-for-like timing).
- The CPU reaches 98 to 100 °C. Recorded throttling was small: at most 11 s during a 5-minute `check`.
- 2 GB swap file, swappiness 60, zswap off, no zram device seen. About 0.5 GB was already swapped before
  the final runs.
- **Not tested:** the `performance` profile, more swap and zram. These change system settings. Given that `check` hits the cap, closing other programs is the cheapest help.

## How it was measured

- Separate worktree and Gradle user home. Dependencies and build logic already present; build cache and
  configuration cache off unless that was the thing tested.
- "Clean" means after `clean`, normally with a new daemon. Edit timings had a running (warm) daemon. The
  operating system's file cache was not cleared, and a true first-ever build was not compared.
- Each run in a `systemd-run` scope with `MemoryMax=4500M`, `MemorySwapMax=1G`, one build at a time. The
  longer plain `./gradlew` run had 5.2 GB and 1.2 GB (`runs/plain-auto`).
- Memory is the build's non-file-cache (anonymous) memory, sampled every 2 s. Times are wall clock.
- Most results are single runs. Treat differences under about 15% as noise.
- Raw logs, profiles and samples: `runs/`, not included in this branch.

## Found along the way

- `TestSampleResult.testSubResultsFalsePause` is flaky on this laptop: 5 failures in 8 runs with either
  Kotlin setting (18 to 20 ms against a 16 ms limit), on unmodified code.
- `HttpRequestInterruptTest` failed once on macOS CI on the kapt branch. It looks timing-related; not rerun.

## Possible code changes

1. Give `BatchTest` declared outputs so unchanged batch tests are skipped (a no-change `check` takes 141 s).
   Every input must be declared, or tests will be wrongly skipped.
2. Replace the sleeps in the `TestCacheManager*` tests.
3. Widen the timing tolerance, or control the clock, in `TestSampleResult` (a fix is on the
   `fix-flaky-timing-tests` branch).
4. Fix the configuration cache blockers.
