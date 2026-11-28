#!/usr/bin/env python3
"""Print the annotation-processor outputs in a built tree as JSON: ServiceLoader entries and Log4j plugin caches."""
import hashlib, json, sys
from pathlib import Path

out = {}
for build in Path(sys.argv[1], "src").rglob("build"):
    for top in ("classes", "tmp/kapt3/classes"):
        for meta in (build / top).rglob("META-INF"):
            module = str(build.parent.relative_to(sys.argv[1]))
            source_set = meta.parent.name
            for f in meta.rglob("*"):
                key = f"{module} {source_set} {f.relative_to(meta)}"
                if f.is_file() and f.parent.name == "services":
                    out[key] = sorted(set(out.get(key, [])) | {l.strip() for l in f.read_text().splitlines() if l.strip()})
                elif f.name == "Log4j2Plugins.dat":
                    out[key] = [hashlib.sha256(f.read_bytes()).hexdigest()]
print(json.dumps(out, indent=1, sort_keys=True))
