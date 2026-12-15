"""Synthetic CPU and SQLite workloads only. Run as a script in a separate process."""

import os
import tempfile
from pathlib import Path
from time import perf_counter
from datetime import date, timedelta
from benchmark_live import benchmark
import store
from stress_context import build_stress_context


def measure(label, action):
    start = perf_counter()
    result = action()
    print(label, round((perf_counter() - start) * 1000, 1), "ms", flush=True)
    return result


def main():
    for n in (10, 50, 100):
        benchmark(n, 5)
    bars = [
        dict(
            date=str(date(2018, 1, 1) + timedelta(days=i)), adjusted_close=100 + i % 37
        )
        for i in range(1825)
    ]
    measure("stress 1825", lambda: build_stress_context("fixture", bars))
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(CLARITY_DB=str(Path(tmp) / "load.db"), DATABASE_URL="")
        for n in (10000, 100000):

            def write():
                for j in range(0, n, 1000):
                    store.archive(
                        str(n),
                        {
                            str(i): dict(
                                id=i,
                                title="Test earnings",
                                source="fixture",
                                symbols=["A"],
                            )
                            for i in range(j, j + 1000)
                        },
                    )

            measure(f"write {n}", write)
            assert (
                len(
                    measure(
                        f"read 100 of {n}", lambda: store.records(str(n), limit=100)
                    )
                )
                == 100
            )


if __name__ == "__main__":
    main()
