import os
import sys
import time
from pathlib import Path

VERSION = os.environ.get("VERSION", "v1-class")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "versions" / VERSION))
from stats import StationStats

STAGE = os.environ.get("STAGE", "full")


def main() -> None:
    file_path = sys.argv[1]
    cities_temperature: dict[bytes, StationStats] = {}
    get = cities_temperature.get
    local_get = VERSION != "v1-class"  # v2
    t0 = time.perf_counter()
    with open(file_path, "rb") as file:
        if STAGE == "read":
            for line in file:
                pass
        elif STAGE == "parse":
            for line in file:
                city, temp = line.split(b";")
                value = float(temp)
        elif local_get:
            for line in file:
                city, temp = line.split(b";")
                value = float(temp)
                stats = get(city)
                if stats is None:
                    cities_temperature[city] = StationStats(value)
                else:
                    stats.update(value)
        else:
            for line in file:
                city, temp = line.split(b";")
                value = float(temp)
                stats = cities_temperature.get(city)
                if stats is None:
                    cities_temperature[city] = StationStats(value)
                else:
                    stats.update(value)
    print(f"PHASE loop {time.perf_counter() - t0}", file=sys.stderr)
    if STAGE != "full":
        return
    t1 = time.perf_counter()
    for key in sorted(cities_temperature):
        print(f"{key.decode('utf-8')};{cities_temperature[key]}")
    print(f"PHASE output {time.perf_counter() - t1}", file=sys.stderr)


if __name__ == "__main__":
    main()
