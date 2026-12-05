"""Pure helpers shared by the benchmark runner and its tests."""
from __future__ import annotations

from collections import defaultdict
from typing import Iterable

CITIES = ("Lahore", "Karachi", "Islamabad", "Faisalabad", "Multan", "Peshawar")
POLLUTANTS = ("pm25", "pm10", "no2", "so2", "o3", "co")


def make_test_fixture(row_count: int, seed: int = 20261205) -> list[tuple[str, str, float, int]]:
    """Create deterministic TEST_FIXTURE rows; these are not air-quality observations."""
    if row_count < 1:
        raise ValueError("row_count must be at least 1")
    # A local PRNG keeps the fixture stable across runs and independent of global state.
    import random

    rng = random.Random(seed)
    rows: list[tuple[str, str, float, int]] = []
    for index in range(row_count):
        city = CITIES[index % len(CITIES)]
        pollutant = POLLUTANTS[(index // len(CITIES)) % len(POLLUTANTS)]
        value = round(rng.uniform(1.0, 250.0), 4)
        day = index % 30 + 1
        rows.append((city, pollutant, value, day))
    return rows


def sequential_aggregate(rows: Iterable[tuple[str, str, float, int]]) -> dict[tuple[str, str], tuple[int, float, float]]:
    """Equivalent baseline aggregation: count, sum and maximum by city/pollutant."""
    accum: dict[tuple[str, str], list[float]] = defaultdict(lambda: [0.0, 0.0, float("-inf")])
    for city, pollutant, value, _day in rows:
        if value >= 0:
            bucket = accum[(city, pollutant)]
            bucket[0] += 1
            bucket[1] += value
            bucket[2] = max(bucket[2], value)
    return {key: (int(v[0]), round(v[1], 4), round(v[2], 4)) for key, v in accum.items()}


def safe_speedup(baseline_seconds: float, spark_seconds: float) -> float | None:
    if baseline_seconds <= 0 or spark_seconds <= 0:
        return None
    return round(baseline_seconds / spark_seconds, 4)


def safe_efficiency(speedup: float | None, workers: int) -> float | None:
    if speedup is None or workers < 1:
        return None
    return round(speedup / workers, 4)
