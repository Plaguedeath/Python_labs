import os
import sys
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "versions" / "v4-parallel"))
from stats import StationStats

MAX_CHUNK_SIZE = 32 * 1024 * 1024
WORKERS = int(os.environ.get("WORKERS", os.cpu_count()))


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
    values = defaultdict(list)
    for line in chunk.splitlines():
        city, temp = line.split(b";")
        values[city].append(float(temp))
    return {city: StationStats.from_values(v) for city, v in values.items()}


def main() -> None:
    file_path = sys.argv[1]
    cities_temperature: dict[bytes, StationStats] = {}
    with Pool(processes=WORKERS) as pool:
        for part in pool.imap_unordered(process_chunk, chunk_bounds(file_path)):
            for city, stats in part.items():
                total = cities_temperature.get(city)
                if total is None:
                    cities_temperature[city] = stats
                else:
                    total.merge(stats)
    for key in sorted(cities_temperature):
        print(f"{key.decode('utf-8')};{cities_temperature[key]}")


if __name__ == "__main__":
    main()
