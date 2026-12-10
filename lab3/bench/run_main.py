import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import RESULTS, ROWS, append_rows, data_file, series, version_script

VERSIONS = ["v0-dict", "v1-class", "v2-local", "v3-chunks", "v4-parallel"]
RUNS = {"1m": 5, "10m": 5, "100m": 3}


def main() -> None:
    out = RESULTS / "main.csv"
    only = sys.argv[1:]
    if only and out.exists():
        with open(out, encoding="utf-8") as f:
            keep = [r for r in csv.DictReader(f) if r["version"] not in only]
        out.unlink()
        if keep:
            append_rows(out, keep)
    else:
        out.unlink(missing_ok=True)
    for size, runs in RUNS.items():
        for v in only or VERSIONS:
            rows = series(version_script(v), data_file(size), runs,
                          version=v, size=size, rows=ROWS[size],
                          file_mb=data_file(size).stat().st_size / 2**20)
            append_rows(out, rows)


if __name__ == "__main__":
    main()
