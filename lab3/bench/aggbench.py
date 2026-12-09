import csv
import gc
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import RESULTS, VERSIONS, data_file
from microbench import Plain

sys.path.insert(0, str(VERSIONS / "v2-local"))
from stats import StationStats

ROWS = 1_000_000
REPEAT = 15


def load() -> list[tuple[bytes, float]]:
    pairs = []
    with open(data_file("1m"), "rb") as f:
        for line in f:
            city, temp = line.split(b";")
            pairs.append((city, float(temp)))
    return pairs[:ROWS]


def agg_list(pairs):
    d = {}
    get = d.get
    for city, v in pairs:
        s = get(city)
        if s is None:
            d[city] = [v, v, v, 1]
        else:
            if v < s[0]:
                s[0] = v
            s[1] += v
            if v > s[2]:
                s[2] = v
            s[3] += 1


def agg_plain_inline(pairs):
    d = {}
    get = d.get
    for city, v in pairs:
        s = get(city)
        if s is None:
            d[city] = Plain(v)
        else:
            if v < s.min:
                s.min = v
            if v > s.max:
                s.max = v
            s.sum += v
            s.count += 1


def agg_plain_method(pairs):
    d = {}
    get = d.get
    for city, v in pairs:
        s = get(city)
        if s is None:
            d[city] = Plain(v)
        else:
            s.update(v)


def agg_station(pairs):
    d = {}
    get = d.get
    for city, v in pairs:
        s = get(city)
        if s is None:
            d[city] = StationStats(v)
        else:
            s.update(v)


def agg_station_float(pairs):
    d = {}
    get = d.get
    for city, v in pairs:
        s = get(city)
        if s is None:
            d[city] = StationStats(v)
        else:
            s.update(float(v))


def agg_empty(pairs):
    d = {}
    get = d.get
    for city, v in pairs:
        s = get(city)
        if s is None:
            d[city] = 0


METHODS = {
    "только цикл и dict.get": agg_empty,
    "list, код в цикле (v0)": agg_list,
    "класс, код в цикле": agg_plain_inline,
    "класс, метод update": agg_plain_method,
    "StationStats.update (v2)": agg_station,
    "StationStats.update + float() (v1)": agg_station_float,
}


def main() -> None:
    pairs = load()
    gc.disable()
    for fn in METHODS.values():
        fn(pairs)
    times = {name: [] for name in METHODS}
    for _ in range(REPEAT):
        for name, fn in METHODS.items():
            t0 = time.perf_counter()
            fn(pairs)
            times[name].append(time.perf_counter() - t0)
    gc.enable()
    rows = []
    for name, ts in times.items():
        for i, t in enumerate(ts, 1):
            rows.append({"method": name, "series": i, "ns_per_row": t / len(pairs) * 1e9})
        print(name, round(statistics.median(ts) / len(pairs) * 1e9, 1), flush=True)
    with open(RESULTS / "aggbench.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
