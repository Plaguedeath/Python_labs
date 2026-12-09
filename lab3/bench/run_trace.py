import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import RESULTS, data_file, run_measured, version_script

VERSIONS = ["v0-dict", "v4-parallel"]


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    rows = []
    for v in VERSIONS:
        run_measured(version_script(v), data_file("10m"))  # прогрев
        trace: list = []
        r = run_measured(version_script(v), data_file("10m"), trace=trace)
        for t, cpu, rss, procs in trace:
            rows.append({"version": v, "t": t, "cpu_s": cpu, "rss_mb": rss, "procs": procs})
        print(v, round(r["wall_s"], 2), flush=True)
    with open(RESULTS / "trace.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
