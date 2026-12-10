import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import LAB3, RESULTS, ROWS, append_rows, data_file, series

V3 = LAB3 / "variants" / "v3_param.py"
V4 = LAB3 / "variants" / "v4_workers.py"
RUNS = {"10m": 5, "100m": 3}


def v4_chunk_mb(size: str) -> float:
    file_size = data_file(size).stat().st_size
    return min(32 * 2**20, file_size // (16 * 4)) / 2**20


def main() -> None:
    out = RESULTS / "v4single.csv"
    out.unlink(missing_ok=True)
    for size, runs in RUNS.items():
        configs = {
            "v3, блок 64 МБ": (V3, {"CHUNK_MB": "64"}),
            f"v3, блок как у v4 ({v4_chunk_mb(size):.1f} МБ)": (V3, {"CHUNK_MB": str(v4_chunk_mb(size))}),
            "v4, N = 1": (V4, {"WORKERS": "1"}),
        }
        for name, (script, env) in configs.items():
            append_rows(out, series(script, data_file(size), runs, env=env,
                                    variant=name, size=size, rows=ROWS[size]))


if __name__ == "__main__":
    main()
