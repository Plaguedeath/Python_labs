import mmap
import os
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "versions" / "v3-chunks"))
from stats import StationStats

CHUNK_SIZE = int(float(os.environ.get("CHUNK_MB", "64")) * 2**20)
PARSE = os.environ.get("PARSE", "split")
READ = os.environ.get("READ", "read")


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


def mmap_chunks(file):
    with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        size = len(mm)
        start = 0
        while start < size:
            end = mm.find(b"\n", min(start + CHUNK_SIZE, size) - 1)
            end = size if end == -1 else end + 1
            yield mm[start:end]
            start = end


def process_chunk(chunk: bytes) -> dict[bytes, StationStats]:
    values = defaultdict(list)
    if PARSE == "partition":
        for line in chunk.splitlines():
            city, _, temp = line.partition(b";")
            values[city].append(float(temp))
    else:
        for line in chunk.splitlines():
            city, temp = line.split(b";")
            values[city].append(float(temp))
    return {city: StationStats.from_values(v) for city, v in values.items()}


def main() -> None:
    file_path = sys.argv[1]
    cities_temperature: dict[bytes, StationStats] = {}
    with open(file_path, "rb") as file:
        chunks = mmap_chunks(file) if READ == "mmap" else read_chunks(file)
        for chunk in chunks:
            for city, stats in process_chunk(chunk).items():
                total = cities_temperature.get(city)
                if total is None:
                    cities_temperature[city] = stats
                else:
                    total.merge(stats)
    for key in sorted(cities_temperature):
        print(f"{key.decode('utf-8')};{cities_temperature[key]}")


if __name__ == "__main__":
    main()
