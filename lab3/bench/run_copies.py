import csv
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import LAB3, RESULTS, RUNNER, data_file, version_script

COPIES = [1, 2, 4, 8, 16]
RUNS = 3
WORKLOADS = {
    "v0-dict": (version_script("v0-dict"), {}),
    "v3 64 МБ": (LAB3 / "variants" / "v3_param.py", {"CHUNK_MB": "64"}),
}


def run_copies(script: Path, env: dict, k: int) -> list[dict]:
    env = {**os.environ, **env, "PYTHONIOENCODING": "utf-8"}
    t0 = time.perf_counter()
    procs = [subprocess.Popen([sys.executable, str(RUNNER), str(script), str(data_file("10m"))],
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=env, text=True)
             for _ in range(k)]
    rows = []
    for p in procs:
        _, err = p.communicate()
        wall = time.perf_counter() - t0
        res = next(line for line in err.splitlines() if line.startswith("RES "))
        user, sys_, peak, _ = res.split()[1:]
        rows.append({"wall_s": wall, "user_s": float(user), "sys_s": float(sys_),
                     "peak_mb": float(peak) / 2**20})
    return rows


def main() -> None:
    out = RESULTS / "copies.csv"
    rows = []
    for name, (script, env) in WORKLOADS.items():
        run_copies(script, env, 1)
        for k in COPIES:
            for r in range(1, RUNS + 1):
                for i, row in enumerate(run_copies(script, env, k), 1):
                    rows.append({"workload": name, "copies": k, "run": r, "copy": i, **row})
                print(name, k, r, round(max(x["wall_s"] for x in rows[-k:]), 2), flush=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
