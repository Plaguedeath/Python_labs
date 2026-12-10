import csv
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

import psutil

sys.path.insert(0, str(Path(__file__).parent))
from common import RESULTS, VERSIONS, data_file

sys.path.insert(0, str(VERSIONS / "v3-chunks"))
from stats import StationStats

TOTAL_MB = 64
CHUNKS_MB = [0.25, 1, 4, 16, 64]
LIST_SIZES = [10**3, 10**4, 10**5, 3 * 10**5, 10**6, 3 * 10**6, 10**7]
REPEAT = 5


def load(total: int) -> bytes:
    with open(data_file("10m"), "rb") as f:
        data = f.read(total)
    return data[: data.rfind(b"\n") + 1]


def split_chunks(data: bytes, size: int) -> list[bytes]:
    chunks, start = [], 0
    while start < len(data):
        end = data.rfind(b"\n", start, start + size) + 1 or len(data)
        chunks.append(data[start:end])
        start = end
    return chunks


def steps(chunks: list[bytes]) -> dict[str, float]:
    t = {"splitlines": 0.0, "parse": 0.0, "aggregate": 0.0}
    for chunk in chunks:
        t0 = time.perf_counter()
        lines = chunk.splitlines()
        t1 = time.perf_counter()
        values = defaultdict(list)
        for line in lines:
            city, temp = line.split(b";")
            values[city].append(float(temp))
        t2 = time.perf_counter()
        {city: StationStats.from_values(v) for city, v in values.items()}
        t3 = time.perf_counter()
        t["splitlines"] += t1 - t0
        t["parse"] += t2 - t1
        t["aggregate"] += t3 - t2
        del lines, values
    return t


def sum_ns(n: int, keys: int) -> float:
    lists = [[] for _ in range(keys)]
    for i in range(n):
        lists[i % keys].append(float(i % 1000) / 10)
    reps = max(1, 10**7 // n)
    t0 = time.perf_counter()
    for _ in range(reps):
        for lst in lists:
            sum(lst)
    return (time.perf_counter() - t0) / reps / n * 1e9


def main() -> None:
    data = load(TOTAL_MB * 2**20)
    rows_n = data.count(b"\n")
    out = []
    for mb in CHUNKS_MB:
        chunks = split_chunks(data, int(mb * 2**20))
        steps(chunks)
        me = psutil.Process()
        pf0, cpu0 = me.memory_info().num_page_faults, me.cpu_times()
        runs = [steps(chunks) for _ in range(REPEAT)]
        pf1, cpu1 = me.memory_info().num_page_faults, me.cpu_times()
        out.append({"chunk_mb": mb, "step": "page_faults_per_1k_rows",
                    "ns_per_row": (pf1 - pf0) / REPEAT / rows_n * 1000})
        out.append({"chunk_mb": mb, "step": "sys_ns_per_row",
                    "ns_per_row": (cpu1.system - cpu0.system) / REPEAT / rows_n * 1e9})
        for step in runs[0]:
            ns = statistics.median(r[step] for r in runs) / rows_n * 1e9
            out.append({"chunk_mb": mb, "step": step, "ns_per_row": ns})
        print(mb, {o["step"]: round(o["ns_per_row"], 1) for o in out[-5:]}, flush=True)
    with open(RESULTS / "chunkbench.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)

    sums = []
    for keys in [1, 411]:
        for n in LIST_SIZES:
            ns = statistics.median(sum_ns(n, keys) for _ in range(REPEAT))
            sums.append({"keys": keys, "n": n, "data_mb": n * 32 / 2**20, "ns_per_element": ns})
            print(keys, n, round(ns, 2), flush=True)
    with open(RESULTS / "listsum.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(sums[0]))
        w.writeheader()
        w.writerows(sums)


if __name__ == "__main__":
    main()
