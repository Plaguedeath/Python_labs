import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import LAB3, RESULTS, ROWS, append_rows, data_file, series, version_script

V3 = LAB3 / "variants" / "v3_param.py"
CHUNKS_MB = [0.25, 1, 4, 16, 64, 256]
RUNS = 5


def main() -> None:
    out = RESULTS / "variants.csv"
    out.unlink(missing_ok=True)

    def run(script, size, env, **factors):
        base = {"variant": "", "chunk_mb": 64.0, "parse": "split", "read": "read"}
        rows = series(script, data_file(size), RUNS, env,
                      **{**base, **factors}, size=size, rows=ROWS[size])
        append_rows(out, rows)

    for size in ["1m", "10m"]:
        for mb in CHUNKS_MB:
            run(V3, size, {"CHUNK_MB": str(mb)}, experiment="chunk", variant=f"v3 chunk {mb} МБ",
                chunk_mb=float(mb))
    run(V3, "10m", {"PARSE": "partition"}, experiment="parse", variant="v3 partition", parse="partition")
    run(V3, "10m", {"READ": "mmap"}, experiment="read", variant="v3 mmap", read="mmap")
    for v in ["v1-class", "v1-noslots"]:
        run(version_script(v), "10m", None, experiment="slots", variant=v)


if __name__ == "__main__":
    main()
