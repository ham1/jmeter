#!/usr/bin/env python3
"""Write specs/edit-{base,daemon,kapt}.json: warm-daemon rebuilds after small source edits.
base compiles Kotlin in-process; daemon and kapt use the Kotlin daemon."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
# the settings of the baseline compile, without its task names
settings = [a for a in json.loads((HERE / "specs/c-base.json").read_text())["phases"][1]["args"]
            if a.startswith("-")] + ["-Pkotlin.build.report.output=file"]
FILES = {
    "core": "src/core/src/main/java/org/apache/jmeter/samplers/SampleResult.java",
    "http": "src/protocol/http/src/main/java/org/apache/jmeter/protocol/http/sampler/HTTPSamplerBase.java",
    "kt": "src/core/src/main/kotlin/org/apache/jmeter/testelement/removeOrSet.kt",
}
TESTS = {
    "core": [":src:core:test", "--tests", "org.apache.jmeter.samplers.TestSampleResult"],
    "http": [":src:protocol:http:test", "--tests", "org.apache.jmeter.protocol.http.sampler.TestRedirects"],
}


def edit(*args):
    mode, key, *rest = args
    return {"shell": " ".join(["python3 -I", str(HERE / "edit.py"), mode, FILES[key], *rest])}


def phase(name, tasks):
    return {"name": name, "args": tasks + settings}


def without_in_process(phases):
    return [{**p, "args": [a for a in p["args"] if a != IN_PROCESS]} if "args" in p else p for p in phases]


IN_PROCESS = "-Pkotlin.compiler.execution.strategy=in-process"

for label in ("edit-base", "edit-daemon", "edit-kapt"):
    everything = ["classes", "testClasses"]
    phases = [{"shell": "rm -rf build/reports/kotlin-build"}, phase("clean", ["clean"]), phase("build", everything)]
    phases += [edit("add", key, "zzProbe") for key in FILES]
    phases += [phase("absorb", everything), phase("noop", everything)]
    for r in (1, 2):
        phases += [edit("body", "core", "zzProbe", f"{r}"), phase(f"core-body-{r}", everything),
                   edit("add", "core", f"zzAbi{r}"), phase(f"core-abi-{r}", everything),
                   edit("body", "http", "zzProbe", f"{r}"), phase(f"http-body-{r}", everything),
                   edit("add", "http", f"zzAbi{r}"), phase(f"http-abi-{r}", everything),
                   edit("body", "kt", "zzProbe", f"{r}"), phase(f"kt-body-{r}", everything)]
    for r in (1, 2, 3):
        for key, tasks in TESTS.items():
            phases += [edit("body", key, "zzProbe", f"{10 + r}"), phase(f"loop-{key}-{r}", tasks)]
    phases.append({"shell": f"cp -r build/reports/kotlin-build {HERE}/runs/{label}/"})
    if label != "edit-base":
        phases = without_in_process(phases)
    (HERE / "specs" / f"{label}.json").write_text(
        json.dumps({"label": label, "phases": phases, "timeout_s": 2400}, indent=1))
