import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import RESULTS, append_rows, data_file, series, version_script

VERSIONS = ["v0-dict", "v4-parallel"]
STATIONS = [10, 50, 100, 200, 411]
RUNS = 5


def main() -> None:
    out = RESULTS / "dictsize.csv"
    out.unlink(missing_ok=True)
    for v in VERSIONS:
        for k in STATIONS:
            name = "10m" if k == 411 else f"10m_s{k}"
            rows = series(version_script(v), data_file(name), RUNS,
                          version=v, stations=k, rows=10_000_000)
            append_rows(out, rows)


if __name__ == "__main__":
    main()
