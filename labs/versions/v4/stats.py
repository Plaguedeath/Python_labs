from __future__ import annotations


class StationStats:
    

    __slots__ = ("_min", "_max", "_sum", "_count")

    def __init__(self, value: float | None = None) -> None:


        self._min: float | None = None
        self._max: float | None = None
        self._sum: float = 0.0
        self._count: int = 0


        if value is not None:
            self.update(value)

    @classmethod
    def from_values(cls, values: list[float]) -> StationStats:
        """Альтернативный конструктор: min/max/sum по списку считаются на C."""
        stats = cls()
        if values:
            stats._min = min(values)
            stats._max = max(values)
            stats._sum = sum(values)
            stats._count = len(values)
        return stats

    def update(self, value: float) -> None:
       
        val = value  # v2: без лишнего float(), значение уже float

        if self._count == 0:
            self._min = val
            self._max = val

        else:
            if val < self._min:  
                self._min = val
            if val > self._max:  
                self._max = val


        self._sum += val
        self._count += 1

    def merge(self, other: StationStats) -> None:
        
        
        
        if other._count == 0:
            return

        if self._count == 0:
            self._min = other._min
            self._max = other._max
            self._sum = other._sum
            self._count = other._count
            return

        if other._min is not None and (self._min is None or other._min < self._min):
            self._min = other._min


        if other._max is not None and (self._max is None or other._max > self._max):
            self._max = other._max

        self._sum += other._sum
        self._count += other._count

    @property
    def min(self) -> float | None:
        return self._min

    @property
    def max(self) -> float | None:
        return self._max

    @property
    def count(self) -> int:
        return self._count

    @property
    def mean(self) -> float | None:
        if self._count == 0:
            return None
        
        return round(self._sum / self._count, 1)

    def __repr__(self) -> str:
        return f"{self.min};{self.mean};{self.max}"