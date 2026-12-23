"""Offline demo benchmark. Never connect to a configured user database."""

import json
import os
import statistics
import tempfile
import time
from pathlib import Path
import numpy as np
from quant import analyze
from impact import map_assets
from knowledge import propagate
from datetime import datetime, timezone
from market_data import aligned_returns
import store


def bench(repeats=5):
    timings = {}

    def timed(name, run):
        run()
        durations = []
        for _ in range(repeats):
            start = time.perf_counter()
            run()
            durations.append((time.perf_counter() - start) * 1000)
        timings[name] = [
            round(statistics.median(durations), 3),
            round(max(durations), 3),
        ]

    rng = np.random.default_rng(42)
    for n in (20, 50):
        matrix = rng.normal(0, 0.01, size=(2520, n))
        w = [1 / n] * n
        timed(f"risk_{n}x2520", lambda: analyze(w, matrix))
    dates = np.arange("2016-01-01", "2026-01-01", dtype="datetime64[D]")
    dates = dates[np.is_busday(dates)].astype(str).tolist()
    series = {
        str(i): dict(
            zip(dates, 100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(dates)))))
        )
        for i in range(50)
    }
    timed("align_50x10y", lambda: aligned_returns(series))
    edges = [
        dict(
            verified=True,
            source="MARKET",
            target=str(i),
            evidence="fixture",
            relationship="factor",
        )
        for i in range(10000)
    ]
    timed("direct_graph_10000", lambda: map_assets(["MARKET"], edges))
    instant = datetime.now(timezone.utc)
    for edge in edges:
        edge["observed_at"] = instant.isoformat()
    timed("dated_graph_10000", lambda: propagate(["MARKET"], edges, instant))
    for n in (1000, 10000):
        kind = f"catalog{n}"
        assets = {str(i): dict(id=i, ticker=f"T{i}") for i in range(n)}
        timed(f"upsert_{n}", lambda: store.archive(kind, assets))
        timed(f"scan_{n}", lambda: store.records(kind))
        if hasattr(store, "get_record"):
            timed(f"lookup_{n}", lambda: store.get_record(kind, str(n - 1)))
    store.archive(
        "news",
        {
            str(i): dict(title=f"news {i}", published="2025-01-01", source="fixture")
            for i in range(20000)
        },
    )
    timed("news_20000", lambda: store.records("news"))
    if hasattr(store, "get_record"):
        timed("news_last50", lambda: store.records("news", limit=50))
    return timings


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        os.environ["CLARITY_DB"] = str(Path(temp) / "bench.db")
        os.environ.pop("DATABASE_URL", None)
        print(json.dumps(bench(), indent=2))
