import os
import sys
import time
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "versions" / "v4-parallel"))
from stats import StationStats

STAGE = os.environ.get("STAGE", "full")
MAX_CHUNK_SIZE = 32 * 1024 * 1024


def chunk_bounds(file_path: str) -> list[tuple[str, int, int]]:
    size = os.path.getsize(file_path)
    chunk_size = max(1, min(MAX_CHUNK_SIZE, size // (os.cpu_count() * 4)))
    bounds = []
    with open(file_path, "rb") as file:
        start = 0
        while start < size:
            file.seek(min(start + chunk_size, size))
            file.readline()
            end = min(file.tell(), size)
            bounds.append((file_path, start, end))
            start = end
    return bounds


def process_chunk(args: tuple[str, int, int]) -> dict[bytes, StationStats]:
    file_path, start, end = args
    with open(file_path, "rb") as file:
        file.seek(start)
        chunk = file.read(end - start)
    if STAGE == "read":
        return {}
    if STAGE == "parse":
        for line in chunk.splitlines():
            city, temp = line.split(b";")
            float(temp)
        return {}
    values = defaultdict(list)
    for line in chunk.splitlines():
        city, temp = line.split(b";")
        values[city].append(float(temp))
    return {city: StationStats.from_values(v) for city, v in values.items()}


def main() -> None:
    file_path = sys.argv[1]
    cities_temperature: dict[bytes, StationStats] = {}
    t0 = time.perf_counter()
    with Pool() as pool:
        for part in pool.imap_unordered(process_chunk, chunk_bounds(file_path)):
            for city, stats in part.items():
                total = cities_temperature.get(city)
                if total is None:
                    cities_temperature[city] = stats
                else:
                    total.merge(stats)
    print(f"PHASE loop {time.perf_counter() - t0}", file=sys.stderr)
    if STAGE != "full":
        return
    t1 = time.perf_counter()
    for key in sorted(cities_temperature):
        print(f"{key.decode('utf-8')};{cities_temperature[key]}")
    print(f"PHASE output {time.perf_counter() - t1}", file=sys.stderr)


if __name__ == "__main__":
    main()
