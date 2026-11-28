#!/usr/bin/env python3
"""Summarise bench.py runs. report.py            -> one line per phase of every run
report.py LABEL PHASE      -> profile summary and slowest tasks of that phase"""
import html, json, re, sys
from pathlib import Path

RUNS = Path(__file__).resolve().parent / "runs"


def secs(text):
    total = 0.0
    for value, unit in re.findall(r"([\d.]+)(d|h|m(?!s)|s)", text):
        total += float(value) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[unit]
    return total


def rows(page):
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        yield [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]


def profile(path):
    summary, tasks = {}, []
    for c in rows(path.read_text()):
        if len(c) == 2 and not c[0].startswith(":"):
            summary.setdefault(c[0], secs(c[1]))
        elif len(c) == 3 and c[0].startswith(":") and c[0].count(":") > 1:
            tasks.append((secs(c[1]), c[0], c[2]))
    return summary, tasks


if len(sys.argv) > 2:
    summary, tasks = profile(RUNS / sys.argv[1] / f"profile-{sys.argv[2]}.html")
    for k, v in summary.items():
        print(f"{v:8.1f}s  {k}")
    kinds = {}
    tasks = [x for x in tasks if x[2] != "(total)"]
    for t, name, state in tasks:
        kind = re.sub(r"(Main|Test|TestFixtures|Jmh)(?=Kotlin|Java|$)", "*", name.rsplit(":", 1)[1])
        kinds[kind] = kinds.get(kind, 0) + t
    print("-- task time by kind (summed)")
    for k, v in sorted(kinds.items(), key=lambda kv: -kv[1])[:12]:
        print(f"{v:8.1f}s  {k}")
    print("-- slowest tasks")
    for t, name, state in sorted(tasks, reverse=True)[:15]:
        print(f"{t:8.1f}s  {name} {state}")
else:
    for f in sorted((p for p in RUNS.glob("*/result.json") if not p.parent.name.startswith("discarded")), key=lambda p: p.stat().st_mtime):
        r = json.loads(f.read_text())
        for p in r["phases"]:
            print(f"{r['label']:16} {p['name']:12} rc={p['rc']} {p['seconds']:7.1f}s anon={p.get('peak_anon_mb', 0):5}MB "
                  f"min_avail={p.get('min_avail_mb', 0):5}MB psi={p.get('max_psi_full10', 0):5} mhz={p.get('mean_mhz', 0)} "
                  f"temp={p.get('max_temp_c', 0):.0f} bat={r['after']['battery']} ac={r['after']['ac']}")
        if r["stopped"] or r["throttle_ms"]:
            print(f"{r['label']:16} stopped={r['stopped']} throttle_ms={r['throttle_ms']}")
