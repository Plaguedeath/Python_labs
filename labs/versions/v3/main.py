import sys
from collections import defaultdict
from stats import StationStats

CHUNK_SIZE = 64 * 1024 * 1024


def read_chunks(file):
    """Читает файл блоками, каждый блок заканчивается целой строкой."""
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
    """Значения копятся в списках, статистика считается через from_values."""
    values = defaultdict(list)
    for line in chunk.splitlines():
        city, temp = line.split(b";")
        values[city].append(float(temp))
    return {city: StationStats.from_values(v) for city, v in values.items()}


def main() -> None:
    file_path = sys.argv[1]
    cities_temperature: dict[bytes, StationStats] = {}

    with open(file_path, "rb") as file:
        for chunk in read_chunks(file):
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
