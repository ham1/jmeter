#!/usr/bin/env python3
"""Run Gradle phases in a memory-capped systemd scope and sample resource use.

Usage: python3 -I bench.py SPEC.json
SPEC: {"label": str, "phases": [{"name": str, "args": [str]}], "timeout_s": int}
Writes runs/<label>/{result.json,samples.csv,<phase>.log,profile-<phase>.html}.
"""
import csv, json, os, shutil, subprocess, sys, time
from pathlib import Path

HOME = Path.home()
RESULTS = Path(__file__).resolve().parent
REPO = HOME / "dev/jmeter-wt/build-perf"
ENV = dict(os.environ,
           JAVA_HOME=str(HOME / ".gradle/jdks/eclipse_adoptium-21-amd64-linux.2"),
           GRADLE_USER_HOME=str(HOME / "dev/jmeter-wt/build-perf-home"))
MEM_MAX, SWAP_MAX = "4500M", "1G"
MB = 1024 * 1024


def read(path, default=""):
    try:
        return Path(path).read_text()
    except OSError:
        return default


def meminfo(key):
    for line in read("/proc/meminfo").splitlines():
        if line.startswith(key + ":"):
            return int(line.split()[1]) // 1024
    return 0


def psi_full():
    for line in read("/proc/pressure/memory").splitlines():
        if line.startswith("full"):
            fields = dict(f.split("=") for f in line.split()[1:])
            return float(fields["avg10"]), int(fields["total"])
    return 0.0, 0


def gradle_processes():
    """(pid, cmdline) of every Gradle client or daemon on the machine."""
    found = []
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():
            continue
        cmd = read(p / "cmdline").replace("\0", " ")
        argv0 = cmd.split(" ", 1)[0]
        if argv0.endswith("java") and any(
                s in cmd for s in ("GradleDaemon", "gradle-wrapper.jar", "GradleWrapperMain")):
            found.append((int(p.name), cmd))
    return found


def category(cmd):
    if "GradleDaemon" in cmd and "gradle-daemon-main" in cmd:
        return "daemon"
    if "KotlinCompileDaemon" in cmd:
        return "kotlin_daemon"
    if "gradle-wrapper.jar" in cmd:
        return "client"
    if "Gradle Test Executor" in cmd:
        return "test_worker"
    if "GradleWorkerMain" in cmd:
        return "compile_worker"
    if "org.apache.jmeter" in cmd:
        return "batch_jmeter"
    return "other_java"


def package_temp():
    for z in Path("/sys/class/thermal").glob("thermal_zone*"):
        if read(z / "type").strip() == "x86_pkg_temp":
            return int(read(z / "temp", "0")) / 1000
    return 0


def avg_mhz():
    f = [int(read(p, "0")) for p in Path("/sys/devices/system/cpu").glob("cpu[0-9]*/cpufreq/scaling_cur_freq")]
    return sum(f) / len(f) / 1000 if f else 0


def throttle():
    base = "/sys/devices/system/cpu/cpu0/thermal_throttle/package_throttle_"
    return int(read(base + "count", "0")), int(read(base + "total_time_ms", "0"))


def power():
    return {"ac": read("/sys/class/power_supply/AC/online").strip(),
            "battery": read("/sys/class/power_supply/BAT0/capacity").strip(),
            "profile": subprocess.run(["powerprofilesctl", "get"], capture_output=True, text=True).stdout.strip()}


def inner(spec_path):
    """Runs inside the scope."""
    spec = json.loads(Path(spec_path).read_text())
    if spec.get("system_java"):
        ENV.pop("JAVA_HOME", None)
    out = RESULTS / "runs" / spec["label"]
    cg = "/sys/fs/cgroup" + read("/proc/self/cgroup").strip().split("::", 1)[1]
    (out / "cgroup").write_text(cg)
    phases = []
    try:
        for ph in spec["phases"]:
            if ph.get("shell"):
                subprocess.run(ph["shell"], shell=True, cwd=REPO, check=True)
                continue
            shutil.rmtree(REPO / "build/reports/profile", ignore_errors=True)
            cmd = ["./gradlew", "--console=plain", "--profile"] + [os.path.expandvars(a) for a in ph["args"]]
            start = time.time()
            with open(out / (ph["name"] + ".log"), "w") as log:
                log.write(" ".join(cmd) + "\n")
                log.flush()
                rc = subprocess.run(cmd, cwd=REPO, env=ENV, stdout=log, stderr=subprocess.STDOUT).returncode
            end = time.time()
            for f in (REPO / "build/reports/profile").glob("profile-*.html"):
                shutil.copy(f, out / f"profile-{ph['name']}.html")
            phases.append({"name": ph["name"], "args": ph["args"], "rc": rc,
                           "start": start, "end": end, "seconds": round(end - start, 1)})
            (out / "phases.json").write_text(json.dumps(phases, indent=1))
        (out / "cgroup_end.json").write_text(json.dumps({
            "memory_peak_mb": int(read(cg + "/memory.peak", "0")) // MB,
            "memory_events": read(cg + "/memory.events")}))
    finally:
        subprocess.run(["./gradlew", "--stop"], cwd=REPO, env=ENV, capture_output=True)


def sample(cg):
    stat = dict(l.split() for l in read(cg + "/memory.stat").splitlines())
    row = {"t": round(time.time(), 1),
           "cg_current_mb": int(read(cg + "/memory.current", "0")) // MB,
           "anon_mb": int(stat.get("anon", 0)) // MB,
           "swap_mb": int(read(cg + "/memory.swap.current", "0")) // MB,
           "avail_mb": meminfo("MemAvailable"),
           "psi_full10": psi_full()[0],
           "mhz": round(avg_mhz()), "temp_c": package_temp()}
    pids = []
    for f in Path(cg).rglob("cgroup.procs"):
        pids += read(f).split()
    for pid in pids:
        cmd = read(f"/proc/{pid}/cmdline").replace("\0", " ")
        if not cmd.split(" ", 1)[0].endswith("java"):
            continue
        rss = 0
        for line in read(f"/proc/{pid}/status").splitlines():
            if line.startswith("VmRSS:"):
                rss = int(line.split()[1]) // 1024
        key = "rss_" + category(cmd)
        row[key] = row.get(key, 0) + rss
    return row, {int(p) for p in pids}


def main(spec_path):
    spec = json.loads(Path(spec_path).read_text())
    label = spec["label"]
    out = RESULTS / "runs" / label
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    result = {"label": label}

    waited = time.time()
    while gradle_processes():
        if time.time() - waited > spec.get("wait_s", 1800):
            sys.exit(f"{label}: another Gradle process is still present: {[p for p, _ in gradle_processes()]}")
        time.sleep(15)
    # start every run from a similar thermal state
    cool = time.time()
    while package_temp() > 55 and time.time() - cool < 120:
        time.sleep(5)

    result["before"] = dict(power(), avail_mb=meminfo("MemAvailable"), temp_c=package_temp(),
                            swap_used_mb=meminfo("SwapTotal") - meminfo("SwapFree"))
    thr0, psi0 = throttle(), psi_full()[1]
    mem_max, swap_max = MEM_MAX, SWAP_MAX
    if spec.get("mem_max") == "auto":
        # just under what is free now; the margin matches the 500 MB at which the monitor stops a run
        mem_max = f"{meminfo('MemAvailable') - 500}M"
        swap_max = f"{meminfo('SwapFree') - 300}M"
    result["cap"] = {"memory": mem_max, "swap": swap_max}
    print("cap", result["cap"], flush=True)
    unit = f"jmperf-{label}-{int(time.time())}"
    proc = subprocess.Popen(
        ["systemd-inhibit", "--what=sleep:idle", "--why=JMeter build measurement",
         "systemd-run", "--user", "--scope", "--quiet", f"--unit={unit}",
         "-p", f"MemoryMax={mem_max}", "-p", f"MemorySwapMax={swap_max}",
         sys.executable, "-I", str(Path(__file__).resolve()), "--inner", spec_path])
    rows, bad, stopped, start = [], 0, None, time.time()
    while proc.poll() is None:
        time.sleep(2)
        cg = read(out / "cgroup")
        if not cg:
            continue
        row, mine = sample(cg)
        rows.append(row)
        bad = bad + 1 if row["avail_mb"] < 500 or row["psi_full10"] > 15 else 0
        foreign = [p for p, _ in gradle_processes() if p not in mine and Path(f"/proc/{p}").exists()]
        if bad >= 6:
            stopped = f"thrashing: avail={row['avail_mb']}MB psi_full10={row['psi_full10']}"
        elif foreign:
            stopped = f"another Gradle process appeared: {foreign}"
        elif time.time() - start > spec.get("timeout_s", 1800):
            stopped = "timeout"
        if stopped:
            subprocess.run(["systemctl", "--user", "stop", unit + ".scope"])
            break
    proc.wait()

    keys = sorted({k for r in rows for k in r}, key=lambda k: (k != "t", k))
    with open(out / "samples.csv", "w", newline="") as f:
        w = csv.DictWriter(f, keys, restval=0)
        w.writeheader()
        w.writerows(rows)

    phases = json.loads(read(out / "phases.json", "[]"))
    for ph in phases:
        win = [r for r in rows if ph["start"] <= r["t"] <= ph["end"] + 2]
        if win:
            ph["peak_anon_mb"] = max(r["anon_mb"] for r in win)
            ph["peak_anon_plus_swap_mb"] = max(r["anon_mb"] + r["swap_mb"] for r in win)
            ph["min_avail_mb"] = min(r["avail_mb"] for r in win)
            ph["max_psi_full10"] = max(r["psi_full10"] for r in win)
            ph["mean_mhz"] = round(sum(r["mhz"] for r in win) / len(win))
            ph["max_temp_c"] = max(r["temp_c"] for r in win)
            ph["peak_rss_mb"] = {k[4:]: max(r.get(k, 0) for r in win)
                                 for k in keys if k.startswith("rss_") and any(r.get(k) for r in win)}
    thr1, psi1 = throttle(), psi_full()[1]
    result.update(phases=phases, stopped=stopped, wall_s=round(time.time() - start, 1),
                  throttle_events=thr1[0] - thr0[0], throttle_ms=thr1[1] - thr0[1],
                  psi_full_stall_s=round((psi1 - psi0) / 1e6, 1),
                  after=power(), **json.loads(read(out / "cgroup_end.json", "{}")))
    (out / "result.json").write_text(json.dumps(result, indent=1))
    summary = " | ".join(f"{p['name']} rc={p['rc']} {p['seconds']}s anon={p.get('peak_anon_mb')}MB" for p in phases)
    print(f"{label}: {summary} | stopped={stopped} throttle_ms={result['throttle_ms']} "
          f"stall_s={result['psi_full_stall_s']} ac={result['after']['ac']} bat={result['after']['battery']}", flush=True)
    return 1 if stopped else 0


if __name__ == "__main__":
    if sys.argv[1] == "--inner":
        inner(sys.argv[2])
    else:
        sys.exit(main(str(Path(sys.argv[1]).resolve())))
