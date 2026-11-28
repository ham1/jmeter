#!/usr/bin/env python3
"""Write specs/cmd-{after,lean,before}.json: `check` from clean as one invocation, as a person would run it."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMON = ["--max-workers=2", "-PenableErrorprone=false"]
# not part of the recommendation: they pin the comparison against ~/.gradle-independent defaults
PINNED = ["--no-configuration-cache", "--no-build-cache"]
HEAP = "-Dorg.gradle.jvmargs=-Xms256m -Xmx1536m -XX:MaxMetaspaceSize=768m"
VARIANTS = {
    "cmd-after": [HEAP],
    "cmd-lean": [],  # heap from the project's gradle.properties
    "cmd-before": [HEAP, "-Pkotlin.compiler.execution.strategy=in-process"],
}
HOME = Path.home()
GRADLE = (f"JAVA_HOME={HOME}/.gradle/jdks/eclipse_adoptium-21-amd64-linux.2 "
          f"GRADLE_USER_HOME={HOME}/dev/jmeter-wt/build-perf-home ./gradlew")

for label, extra in VARIANTS.items():
    args = COMMON + extra + PINNED
    phases = [{"name": "clean", "args": ["clean"] + args},
              {"name": "check", "args": ["check", "--continue"] + args}]
    if label == "cmd-after":
        for name, tasks in (("dry-check", "check"), ("dry-build", "build"),
                            ("dry-nobatch", "check -x :src:dist-check:batchTests")):
            phases.append({"name": name, "args": tasks.split() + ["--dry-run"] + args})
        # does --stop also end the Kotlin daemon?
        phases.append({"shell": f"{GRADLE} --stop >/dev/null; sleep 15; ps -eo rss,args | grep '[b]uild-perf-home' "
                                f"| grep -c KotlinCompileDaemon > {HERE}/kotlin-daemons-after-stop.txt; true"})
    (HERE / "specs" / f"{label}.json").write_text(
        json.dumps({"label": label, "phases": phases, "timeout_s": 2400}, indent=1))
