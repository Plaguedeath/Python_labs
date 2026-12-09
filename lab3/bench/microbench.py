import csv
import random
import sys
import timeit
import tracemalloc
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import RESULTS, VERSIONS

sys.path.insert(0, str(VERSIONS / "v2-local"))
from stats import StationStats

REPEAT, NUMBER, N_VALUES = 7, 1000, 1000


class Plain:
    def __init__(self, v):
        self.min = self.max = self.sum = v
        self.count = 1

    def update(self, v):
        if v < self.min:
            self.min = v
        if v > self.max:
            self.max = v
        self.sum += v
        self.count += 1


class SlottedOnly:
    __slots__ = ("min", "max", "sum", "count")

    def __init__(self, v):
        self.min = self.max = self.sum = v
        self.count = 1

    def update(self, v):
        if v < self.min:
            self.min = v
        if v > self.max:
            self.max = v
        self.sum += v
        self.count += 1


@dataclass
class DC:
    min: float
    max: float
    sum: float
    count: int

    def update(self, v):
        if v < self.min:
            self.min = v
        if v > self.max:
            self.max = v
        self.sum += v
        self.count += 1


@dataclass(slots=True)
class DCSlots:
    min: float
    max: float
    sum: float
    count: int

    def update(self, v):
        if v < self.min:
            self.min = v
        if v > self.max:
            self.max = v
        self.sum += v
        self.count += 1


METHODS = {
    "list [min,sum,max,n] (v0)": ("s = [0.0, 0.0, 0.0, 1]",
        "if v < s[0]: s[0] = v\n    s[1] += v\n    if v > s[2]: s[2] = v\n    s[3] += 1",
        lambda: [0.0, 0.0, 0.0, 1]),
    "dict": ("s = {'min': 0.0, 'max': 0.0, 'sum': 0.0, 'count': 1}",
        "if v < s['min']: s['min'] = v\n    if v > s['max']: s['max'] = v\n"
        "    s['sum'] += v\n    s['count'] += 1",
        lambda: {"min": 0.0, "max": 0.0, "sum": 0.0, "count": 1}),
    "класс": ("s = Plain(0.0)", "s.update(v)", lambda: Plain(0.0)),
    "класс + __slots__": ("s = SlottedOnly(0.0)", "s.update(v)", lambda: SlottedOnly(0.0)),
    "dataclass": ("s = DC(0.0, 0.0, 0.0, 1)", "s.update(v)", lambda: DC(0.0, 0.0, 0.0, 1)),
    "dataclass(slots=True)": ("s = DCSlots(0.0, 0.0, 0.0, 1)", "s.update(v)",
                              lambda: DCSlots(0.0, 0.0, 0.0, 1)),
    "StationStats (лаба 2)": ("s = StationStats(0.0)", "s.update(v)", lambda: StationStats(0.0)),
}


def bytes_per_object(factory, n: int = 100_000) -> float:
    tracemalloc.start()
    objects = [factory() for _ in range(n)]
    used, _ = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return used / len(objects)


def main() -> None:
    rng = random.Random(1)
    values = [round(rng.gauss(15, 10), 1) for _ in range(N_VALUES)]
    g = {**globals(), "vals": values}
    per_series = NUMBER * N_VALUES

    baseline = timeit.repeat("for v in vals:\n    pass", repeat=REPEAT, number=NUMBER, globals=g)
    base_ns = sorted(baseline)[REPEAT // 2] / per_series * 1e9

    rows = []
    for name, (setup, update, _) in METHODS.items():
        times = timeit.repeat(f"for v in vals:\n    {update}", setup=setup,
                              repeat=REPEAT, number=NUMBER, globals=g)
        for i, t in enumerate(times, 1):
            rows.append({"method": name, "series": i, "ns_raw": t / per_series * 1e9,
                         "ns_per_update": t / per_series * 1e9 - base_ns})
        print(name, round(min(times) / per_series * 1e9 - base_ns, 1), flush=True)

    RESULTS.mkdir(exist_ok=True)
    with open(RESULTS / "micro.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(RESULTS / "micro_memory.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["method", "bytes_per_object"])
        for name, (_, _, factory) in METHODS.items():
            w.writerow([name, bytes_per_object(factory)])


if __name__ == "__main__":
    main()
