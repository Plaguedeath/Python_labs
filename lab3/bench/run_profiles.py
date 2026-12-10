import csv
import os
import pstats
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import LAB3, RESULTS, data_file, version_script

VERSIONS = ["v0-dict", "v1-class", "v2-local", "v3-chunks", "v4-parallel"]
PROF_DIR = LAB3 / "profiles"
PROFILE_RUNNER = Path(__file__).parent / "profile_runner.py"


def func_label(file: str, line: int, func: str) -> str:
    if file == "~":
        return func
    return f"{Path(file).name}:{func}"


def main() -> None:
    PROF_DIR.mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    rows = []
    for v in VERSIONS:
        prof = PROF_DIR / f"{v}.prof"
        subprocess.run([sys.executable, str(PROFILE_RUNNER), str(prof), str(version_script(v)),
                        str(data_file("10m"))], stdout=subprocess.DEVNULL, check=True,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        for (file, line, func), (cc, ncalls, tottime, cumtime, _) in pstats.Stats(str(prof)).stats.items():
            rows.append({"version": v, "func": func_label(file, line, func), "ncalls": ncalls,
                         "tottime": tottime, "cumtime": cumtime})
        print(v, flush=True)
    with open(RESULTS / "profiles.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
