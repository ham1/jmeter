#!/usr/bin/env python3
"""Write specs/full-daemon.json (full-base with the Kotlin daemon) and specs/forks.json."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
IN_PROCESS = "-Pkotlin.compiler.execution.strategy=in-process"


def args_without_in_process(args):
    return [a for a in args if a != IN_PROCESS]


full = json.loads((HERE / "specs/full-base.json").read_text())
full["label"] = "full-daemon"
for p in full["phases"]:
    p["args"] = args_without_in_process(p["args"])
(HERE / "specs/full-daemon.json").write_text(json.dumps(full, indent=1))

settings = [a for a in full["phases"][3]["args"] if a.startswith("-") and not a.startswith("--max-workers")]


def phase(name, tasks, workers, forks=None):
    extra = [] if forks is None else ["-I", str(HERE / "forks.gradle"), f"-Dforks={forks}", "--continue"]
    return {"name": name, "args": tasks.split() + extra + [f"--max-workers={workers}"] + settings}


phases = [phase("setup", "classes testClasses", 2)]
for workers, forks in ((2, 1), (2, 2), (4, 1), (4, 4)):
    phases.append(phase(f"test-w{workers}-f{forks}", "cleanTest test", workers, forks))
(HERE / "specs/forks.json").write_text(json.dumps({"label": "forks", "phases": phases, "timeout_s": 2400}, indent=1))
