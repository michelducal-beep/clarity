"""On-demand comparisons on shared sessions. No implicit benchmark downloads."""

import asyncio
import hashlib
import json
from datetime import datetime, UTC, date, timedelta
import numpy as np
from pydantic import BaseModel
from typing import Literal
from quant import validated_panel
import live_features as lf
import store

REFERENCES = {
    "SPY": ("EODHD", "SPY.US"),
    "BTC": ("CoinGecko", "bitcoin"),
    "ETH": ("CoinGecko", "ethereum"),
}


class Result(BaseModel):
    version: Literal["common-dates-v1"] = "common-dates-v1"
    status: Literal[
        "success",
        "stale",
        "insufficient_evidence",
        "provider_unavailable",
        "unsupported",
    ]
    benchmark: str
    currency: Literal["USD"] = "USD"
    observations: int = 0
    sources: dict[str, str] = {}
    as_of: date | None = None
    beta: float | None = None
    correlation: float | None = None
    return_fraction: float | None = None
    benchmark_fraction: float | None = None
    excess_fraction: float | None = None
    dates: list[date] = []
    portfolio_index: list[float] = []
    benchmark_index: list[float] = []
    rolling_correlation: list[float | None] = []
    input_id: str | None = None
    relative_wealth_fraction: float | None = None
    tracking_error_annualized: float | None = None
    information_ratio: float | None = None
    annualization: int | None = None
    methodology: str = "common-dates-v2; fixed current instrument weights, arithmetic excess and relative wealth separated"
    weight_basis: str = "invested_instruments_only"


def calculate(weights, benchmark, series, today, stale, sources):
    if "__benchmark__" in weights or set(series)!=set(weights)|{"__benchmark__"}:
        raise ValueError("Missing or ambiguous benchmark identity")
    panel = lf.aligned_returns(series, str(today-timedelta(days=1)))
    dates = panel["dates"]
    if (
        len(dates) < 60
        or panel["quality"]["largest_gap"] > 10
        or dates[-1] >= str(today)
    ):
        raise ValueError()
    r = np.asarray(panel["returns"])
    w,r=validated_panel([weights.get(k,0) for k in panel["assets"]],r)
    p = r @ w
    b = r[:,panel["assets"].index("__benchmark__")]
    annual=365 if sources and all(v.startswith("CoinGecko/") for v in sources.values()) else 252
    active=p-b
    te=float(active.std(ddof=1)*np.sqrt(annual))
    pi = 100 * np.cumprod(1 + p)
    bi = 100 * np.cumprod(1 + b)

    def corr(x, y):
        return float(np.corrcoef(x, y)[0, 1]) if min(x.std(), y.std()) > 1e-12 else None

    return Result(
        status="stale"
        if stale or (today - date.fromisoformat(dates[-1])).days > 5
        else "success",
        benchmark=benchmark,
        as_of=dates[-1],
        observations=len(dates),
        sources=sources,
        beta=float(np.cov(p, b)[0, 1] / b.var(ddof=1)) if b.std() > 1e-12 else None,
        correlation=corr(p, b),
        return_fraction=float(pi[-1] / 100 - 1),
        benchmark_fraction=float(bi[-1] / 100 - 1),
        excess_fraction=float((pi[-1] - bi[-1]) / 100),
        relative_wealth_fraction=float(pi[-1]/bi[-1]-1) if bi[-1]>0 else None,
        tracking_error_annualized=te, information_ratio=float(active.mean()*annual/te) if te>1e-12 else None,
        annualization=annual,
        dates=dates,
        portfolio_index=pi.tolist(),
        benchmark_index=bi.tolist(),
        rolling_correlation=[
            None if i < 60 else corr(p[i - 60 : i], b[i - 60 : i])
            for i in range(1, len(p) + 1)
        ],
        input_id=hashlib.sha256(
            json.dumps([weights, series, benchmark], sort_keys=True).encode()
        ).hexdigest(),
    )


async def compare(weights, registry, benchmark):
    today = datetime.now(UTC).date()
    if not weights or len(weights) > 50 or "__benchmark__" in weights or benchmark not in REFERENCES:
        return Result(status="unsupported", benchmark=benchmark)
    try:
        pairs = {key: lf.mapping(registry[key]) for key in weights}
        if len(set(pairs.values())) != len(weights):
            raise ValueError()
    except (ValueError, TypeError, KeyError):
        return Result(status="unsupported", benchmark=benchmark)
    pairs["__benchmark__"] = REFERENCES[benchmark]
    unique = list(dict.fromkeys(pairs.values()))
    answers = await asyncio.gather(
        *(lf.history(*pair, today) for pair in unique), return_exceptions=True
    )
    if any(isinstance(a, Exception) for a in answers):
        return Result(status="provider_unavailable", benchmark=benchmark)
    rows = dict(zip(unique, answers))
    series = {}
    stale = False
    sources = {}
    for key, pair in pairs.items():
        record, fallback = rows[pair]
        sources[key] = "/".join(pair)
        try:
            series[key] = lf.history_series(record,*pair,today)
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError):
            return Result(status="insufficient_evidence", benchmark=benchmark)
        stale |= fallback or (today - date.fromisoformat(max(series[key]))).days > (
            2 if pair[0] == "CoinGecko" else 5
        )
    try:
        result = await asyncio.to_thread(
            calculate, weights, benchmark, series, today, stale, sources
        )
    except (ValueError, ArithmeticError):
        return Result(status="insufficient_evidence", benchmark=benchmark)
    store.archive("benchmark_v1", {result.input_id: result.model_dump(mode="json")})
    return result
