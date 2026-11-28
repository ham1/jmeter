#!/usr/bin/env python3
"""Write one bench.py spec per variant into specs/. Each variant changes one setting from BASE."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = dict(workers=2, parallel=True, heap="1536m", kotlin="in-process", ep=False, cc=False, cache=False)


def args(**kw):
    s = {**BASE, **kw}
    a = [f"--max-workers={s['workers']}",
         "--parallel" if s["parallel"] else "--no-parallel",
         f"-Dorg.gradle.jvmargs=-Xms256m -Xmx{s['heap']} -XX:MaxMetaspaceSize=768m",
         f"-PenableErrorprone={str(s['ep']).lower()}",
         "--configuration-cache" if s["cc"] else "--no-configuration-cache",
         "--build-cache" if s["cache"] else "--no-build-cache"]
    if s["kotlin"]:
        a.append(f"-Pkotlin.compiler.execution.strategy={s['kotlin']}")
    return a


def phase(name, tasks, extra=(), **kw):
    return {"name": name, "args": tasks.split() + list(extra) + args(**kw)}


def write(label, phases, timeout_s=1800):
    (HERE / "specs" / f"{label}.json").write_text(
        json.dumps({"label": label, "phases": phases, "timeout_s": timeout_s}, indent=1))


def compile_run(label, **kw):
    write(label, [phase("clean", "clean", **kw), phase("compile", "classes testClasses", **kw)])


write("prime", [phase("compile", "classes testClasses")])
write("full-base", [
    phase("config-cold", "help"), phase("config-warm", "help"), phase("clean", "clean"),
    phase("compile", "classes testClasses"), phase("style", "style"),
    phase("test", "test", ["--continue"]), phase("check-rest", "check", ["--continue"]),
    phase("check-noop", "check", ["--continue"])], timeout_s=3600)

compile_run("c-base")
compile_run("c-workers3", workers=3)
compile_run("c-workers4", workers=4)
compile_run("c-workers8", workers=8)
compile_run("c-noparallel", parallel=False)
compile_run("c-heap768", heap="768m")
compile_run("c-heap2560", heap="2560m")
compile_run("c-kotlindaemon", kotlin=None)
compile_run("c-errorprone", ep=True)
write("buildcache", [
    phase("clean", "clean", cache=True), phase("populate", "classes testClasses", cache=True),
    phase("clean2", "clean", cache=True), phase("from-cache", "classes testClasses", cache=True)])
for label, cc in (("cc-off", False), ("cc-on", True)):
    write(label, [phase("clean", "clean", cc=cc), phase("compile", "classes testClasses", cc=cc),
                  phase("noop1", "classes testClasses", cc=cc), phase("noop2", "classes testClasses", cc=cc),
                  phase("noop3", "classes testClasses", cc=cc)])
