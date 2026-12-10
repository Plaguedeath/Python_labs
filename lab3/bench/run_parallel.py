import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import LAB3, RESULTS, ROWS, append_rows, data_file, series

SCRIPT = LAB3 / "variants" / "v4_workers.py"
PLAN = {"10m": (list(range(1, 17)), 5), "100m": ([1, 2, 4, 8, 16], 3)}


def main() -> None:
    out = RESULTS / "parallel.csv"
    out.unlink(missing_ok=True)
    for size, (workers, runs) in PLAN.items():
        for n in workers:
            rows = series(SCRIPT, data_file(size), runs, {"WORKERS": str(n)},
                          workers=n, size=size, rows=ROWS[size])
            append_rows(out, rows)


if __name__ == "__main__":
    main()
