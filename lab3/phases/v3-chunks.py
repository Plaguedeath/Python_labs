import os
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "versions" / "v3-chunks"))
from stats import StationStats

STAGE = os.environ.get("STAGE", "full")
CHUNK_SIZE = 64 * 1024 * 1024


def read_chunks(file):
    tail = b""
    while True:
        block = file.read(CHUNK_SIZE)
        if not block:
            if tail:
                yield tail
            return
        block = tail + block
        end = block.rfind(b"\n") + 1
        tail = block[end:]
        yield block[:end]


def process_chunk(chunk: bytes) -> dict[bytes, StationStats]:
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
    with open(file_path, "rb") as file:
        for chunk in read_chunks(file):
            if STAGE == "read":
                continue
            for city, stats in process_chunk(chunk).items():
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
