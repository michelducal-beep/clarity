"""Run with backend dependencies. Deterministic workload, no network or writes."""

import sys
import time
from datetime import date, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from live_features import compute


def benchmark(n=10, runs=20):
    today = date(2026, 1, 1)
    days = [str(today - timedelta(days=i)) for i in range(253, 0, -1)]
    rng = np.random.default_rng(42)
    series = {
        str(i): dict(zip(days, 100 * np.exp(rng.normal(0, 0.01, len(days)).cumsum())))
        for i in range(n)
    }
    registry = {k: {"kind": "crypto"} for k in series}
    weights = {k: (int(k) + 1) * 2 / (n * (n + 1)) for k in series}
    samples = []
    for _ in range(runs + 1):
        start = time.perf_counter()
        report = compute(series, weights, None, registry, today)
        samples.append(1000 * (time.perf_counter() - start))
        assert report["observations"] == 252 and report["sensitivity"]
    print("assets", n, "runs", runs, "p50/p95 ms", np.percentile(samples[1:], [50, 95]))


if __name__ == "__main__":
    benchmark()
