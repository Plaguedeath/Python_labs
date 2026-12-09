import random
import sys
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
STATIONS_FILE = ROOT.parent / "lab2" / "data" / "weather_stations.csv"
BATCH = 100_000
STATION_COUNTS = [10, 50, 100, 200, 411]


def load_stations() -> list[tuple[str, float]]:
    stations = []
    with open(STATIONS_FILE, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            name, mean = line.rstrip("\n").split(";")
            stations.append((name, float(mean)))
    return stations


def generate(n: int, out: Path, stations: list[tuple[str, float]], seed: int = 42) -> None:
    if out.exists():
        print(out.name, "есть")
        return
    rng = random.Random(seed)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        written = 0
        while written < n:
            size = min(BATCH, n - written)
            lines = []
            for name, mean in rng.choices(stations, k=size):
                tenths = max(-999, min(999, round(rng.gauss(mean, 10.0) * 10)))
                lines.append(f"{name};{tenths / 10:.1f}\n")
            f.write("".join(lines))
            written += size
    print(out.name, n)


def main() -> None:
    DATA.mkdir(exist_ok=True)
    stations = load_stations()
    for n, tag in [(1_000_000, "1m"), (10_000_000, "10m"), (100_000_000, "100m")]:
        generate(n, DATA / f"measurements_{tag}.txt", stations)
    for k in STATION_COUNTS:
        if k == len(stations):
            continue
        subset = random.Random(k).sample(stations, k)
        generate(10_000_000, DATA / f"measurements_10m_s{k}.txt", subset)


if __name__ == "__main__":
    sys.exit(main())
