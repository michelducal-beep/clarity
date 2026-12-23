"""Descriptive pre-event SPY market model, using only existing adjusted USD bars."""

from datetime import UTC, date

import live_features
import market_data
import numpy as np
import store
from news_events import digest
from quant import validated_panel

VERSION = "pre-event-spy-v1"
BENCHMARK = "SPY.US"


def _fit(x, y):
    centered = x - x.mean()
    ss = centered @ centered
    if ss / len(x) < 1e-12:
        raise ValueError("Degenerate market variance")
    beta = centered @ (y - y.mean()) / ss
    alpha = y.mean() - beta * x.mean()
    residual = y - alpha - beta * x
    # HC1 for heteroskedasticity. Does not account for serial dependence.
    se = np.sqrt(len(x) / (len(x) - 2) * np.sum((centered * residual) ** 2)) / ss
    return float(alpha), float(beta), float(se)


def estimate(x, y):
    """Last 30 observations are excluded from both fitted validation models."""
    if len(x) < 150 or len(x) != len(y):
        raise ValueError("Not enough common observations")
    train, test = slice(None, -30), slice(-30, None)
    a, b, _ = _fit(x[train], y[train])
    _, beta, se = _fit(x, y)
    return {
        "beta": beta,
        "hc1_se": se,
        "recent_60_beta": _fit(x[-60:], y[-60:])[1],
        "test_n": 30,
        "test_mae": float(np.mean(abs(y[test] - a - b * x[test]))),
        "mean_baseline_mae": float(np.mean(abs(y[test] - y[train].mean()))),
    }


def context(weights, registry, published, today):
    result = {
        "version": VERSION,
        "benchmark": BENCHMARK,
        "currency": "USD",
        "status": "insufficient_evidence",
        "source": "EODHD",
        "interpretation": "historical_association_only",
        "limitations": [
            "Current adjusted vintage and weights, no historical vintage reconstruction",
            "Conditional fit on realized SPY returns, not a forecast or event response",
            "HC1 ignores serial dependence",
        ],
        "assets": {},
        "portfolio": None,
    }
    if not weights:
        return dict(result, reason="valuation_unavailable")
    cutoff = min(today, published.astimezone(UTC).date())
    try:
        # Keep a common panel or abstain. Never renormalize away missing assets.
        ids = sorted(k for k, w in weights.items() if w > 0)
        if not ids or len(ids) > 50 or len(ids) != len(weights):
            raise ValueError()
        symbols = []
        for key in ids:
            asset = registry[key]
            provider, symbol = live_features.mapping(asset)
            if (
                asset.get("currency") != "USD"
                or asset.get("kind") not in {"equity", "etf"}
                or provider != "EODHD"
                or not symbol.endswith(".US")
                or symbol in symbols
            ):
                return dict(result, reason="requires_distinct_usd_us_listings")
            symbols.append(symbol)
        series = {}
        receipts = {}
        for symbol in dict.fromkeys([BENCHMARK, *symbols]):
            row = store.get_record(
                "live_bars", f"{live_features.VERSION}:EODHD:{symbol}"
            )
            if not row:
                return dict(result, reason="missing_cached_history")
            prices = live_features.history_series(row, "EODHD", symbol, today)
            series[symbol] = {d: p for d, p in prices.items() if d < cutoff.isoformat()}
            receipts[symbol] = row["retrieved"]
        panel = market_data.aligned_returns(series)
        if (
            panel["quality"]["largest_gap"] > 5
            or (cutoff - date.fromisoformat(panel["dates"][-1])).days > 5
        ):
            return dict(result, reason="gapped_or_stale_history")
        returns = np.asarray(panel["returns"][-252:])
        if (np.abs(returns) > 0.30).any():
            return dict(result, reason="extreme_move_requires_review")
        x = returns[:, 0]
        w, r = validated_panel(
            [weights[k] for k in ids],
            returns[:, [panel["assets"].index(s) for s in symbols]],
        )
        models = {k: estimate(x, r[:, i]) for i, k in enumerate(ids)}
        portfolio = estimate(x, r @ w)
        return dict(
            result,
            status="estimated",
            assets=models,
            portfolio=portfolio,
            observations=len(x),
            first_return=panel["dates"][-len(x)],
            through=panel["dates"][-1],
            retrieved=receipts,
            input_id=digest([VERSION, ids, symbols, weights, panel]),
        )
    except (ValueError, KeyError, TypeError, ArithmeticError, AttributeError):
        return dict(result, reason="inadequate_or_invalid_panel")
