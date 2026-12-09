import csv

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import LAB3, RESULTS, ROWS, append_rows, data_file, series

PHASES = LAB3 / "phases"
VERSIONS = {
    "v0-dict": (PHASES / "v0-dict.py", {}),
    "v1-class": (PHASES / "v1-class.py", {"VERSION": "v1-class"}),
    "v2-local": (PHASES / "v1-class.py", {"VERSION": "v2-local"}),
    "v3-chunks": (PHASES / "v3-chunks.py", {}),
    "v4-parallel": (PHASES / "v4-parallel.py", {}),
}
STAGES = ["read", "parse", "aggregate", "full"]
RUNS = 5


def main() -> None:
    out = RESULTS / "phases.csv"
    only = sys.argv[1:]
    if only and out.exists():
        with open(out, encoding="utf-8") as f:
            keep = [r for r in csv.DictReader(f) if r["stage"] not in only]
        out.unlink()
        append_rows(out, keep)
    else:
        out.unlink(missing_ok=True)
    for size in ["1m", "10m"]:
        for version, (script, env) in VERSIONS.items():
            for stage in only or STAGES:
                rows = series(script, data_file(size), RUNS, {**env, "STAGE": stage},
                              version=version, size=size, rows=ROWS[size], stage=stage)
                append_rows(out, rows)


if __name__ == "__main__":
    main()
