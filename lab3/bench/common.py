import csv
import os
import subprocess
import sys
import time
from pathlib import Path

import psutil

LAB3 = Path(__file__).resolve().parent.parent
DATA = LAB3 / "data"
RESULTS = LAB3 / "results"
VERSIONS = LAB3 / "versions"
RUNNER = Path(__file__).resolve().parent / "runner.py"

ROWS = {"1m": 1_000_000, "10m": 10_000_000, "100m": 100_000_000}
POLL_S = 0.02  # с


def data_file(name: str) -> Path:
    return DATA / f"measurements_{name}.txt"


def version_script(version: str) -> Path:
    return VERSIONS / version / "main.py"


def run_measured(script: Path, data: Path, env: dict | None = None, trace: list | None = None) -> dict:
    cmd = [sys.executable, str(RUNNER), str(script), str(data)]
    full_env = {**os.environ, "PYTHONIOENCODING": "utf-8", **(env or {})}
    samples = []
    start = time.perf_counter()
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                            env=full_env, text=True, encoding="utf-8")
    try:
        top = psutil.Process(proc.pid)
    except psutil.Error:
        top = None
    while proc.poll() is None:
        if top is not None:
            snap = {}
            try:
                procs = [top, *top.children(recursive=True)]
            except psutil.Error:
                procs = []
            for p in procs:
                try:
                    c = p.cpu_times()
                    snap[p.pid] = (c.user, c.system, p.memory_info().rss)
                except psutil.Error:
                    pass
            samples.append((time.perf_counter() - start, snap))
        time.sleep(POLL_S)
    _, err = proc.communicate()
    wall = time.perf_counter() - start
    if proc.returncode != 0:
        raise RuntimeError(f"{script} завершился с кодом {proc.returncode}:\n{err[-2000:]}")

    res = None
    phases = {}
    for line in err.splitlines():
        if line.startswith("RES "):
            user, system, peak, pid = line.split()[1:]
            res = (float(user), float(system), int(peak), int(pid))
        elif line.startswith("PHASE "):
            _, name, value = line.split()
            phases[name] = float(value)
    user, system, peak, runner_pid = res
    skip = {proc.pid} if proc.pid != runner_pid else set()  # лаунчер uv

    last_cpu: dict[int, tuple[float, float]] = {}
    peak_sum = 0
    for t, snap in samples:
        rss = 0
        for pid, (cu, cs, mem) in snap.items():
            if pid in skip:
                continue
            last_cpu[pid] = (cu, cs)
            rss += mem
        peak_sum = max(peak_sum, rss)
        if trace is not None:
            trace.append((t, sum(cu + cs for cu, cs in last_cpu.values()), rss / 2**20,
                          sum(1 for pid in snap if pid not in skip)))
    children = [v for pid, v in last_cpu.items() if pid != runner_pid]
    child_user = sum(cu for cu, _ in children)
    child_sys = sum(cs for _, cs in children)
    return {
        "wall_s": wall,
        "user_s": user,
        "sys_s": system,
        "child_user_s": child_user,
        "child_sys_s": child_sys,
        "peak_mb": max(peak, peak_sum) / 2**20,
        "procs": 1 + len(children),
        **{f"phase_{k}": v for k, v in phases.items()},
    }


def append_rows(path: Path, rows: list[dict]) -> None:
    RESULTS.mkdir(exist_ok=True)
    old: list[dict] = []
    fields: list[str] = []
    if path.exists():
        with open(path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            fields = list(reader.fieldnames or [])
            old = list(reader)
    for r in rows:
        fields += [k for k in r if k not in fields]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, restval="")
        w.writeheader()
        w.writerows(old)
        w.writerows(rows)


def series(script: Path, data: Path, runs: int, env: dict | None = None, **factors) -> list[dict]:
    run_measured(script, data, env)
    out = []
    for i in range(1, runs + 1):
        r = run_measured(script, data, env)
        out.append({**factors, "run": i, **r})
        print(factors, i, round(r["wall_s"], 2), flush=True)
    return out
