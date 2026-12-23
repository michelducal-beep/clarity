"""USD-only historical portfolio analytics. No synthetic or execution-price fallback."""

import asyncio
import hashlib
import json
import math
import re
from datetime import UTC, date, datetime, timedelta

import numpy as np
from sklearn.covariance import LedoitWolf

import signals
import regimes
import providers
import store
from market_data import aligned_returns
from quant import historical_tail, validated_panel

VERSION = "live-usd-1"

METHOD = {
    "version": VERSION,
    "recent_index": "Up to 21 common periods rebased to 100",
    "replay": "90 calendar days, first close on or before start, maximum 5-day offset, overlapping windows, at least 30 endpoints",
    "diagnostics_version": "PCA-risk-1/fear-1/tail-mass-v2",
    "diagnostics": "v3 zero annual hurdle, 95% historical signed loss exact tail mass, rolling 60 common returns",
    "annualization": "365 for crypto-only panels; 252 for equity or mixed common-close panels; intervals can span weekends/holidays and close times differ. Descriptive approximation, not a calendar-day forecast.",
    "risk_scope": "fixed current weights of priced instruments, excludes unverified cash; adjusted equity closes and crypto price returns",
    "index": "Daily fixed weights on intersecting dates; no flows or execution costs",
    "risk": "Ledoit-Wolf volatility, Euler contributions; sample Pearson and PCA",
    "stress": "21-session RMS downside percentile versus up to 252 previous windows, minimum 60",
    "diversification": "Experimental 100*(1 - absolute correlation weighted by pairwise capital incl. diagonal), full period 70%, negative portfolio days 30%",
    "sentiment": "Experimental price proxy, equal-weight ranks of 21-day momentum, drawdown and inverse downside. Not investor emotion.",
    "units": "USD index normalized at 100, returns and weights in fractions, scores in points",
}


def mapping(item, *, local_price=False):
    refs = item["providers"]
    if item["kind"] == "crypto":
        slug = refs["coingecko"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,99}", slug):
            raise ValueError()
        return "CoinGecko", slug
    code = refs.get("eod") or refs.get("eodhd")
    us = item.get("mic") in {"XNYS", "XNAS", "ARCX", "XASE"}
    if not code and us and refs.get("sec"):
        code = item["ticker"].upper().replace(".", "-") + ".US"
    if (
        (
            not local_price
            and item.get("currency") != "USD"
            and not (us and refs.get("sec") and item.get("currency") is None)
        )
        or not code
        or not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{0,30}\.[A-Z0-9]{1,10}", code)
    ):
        raise ValueError()
    return "EODHD", code


def number(x):
    if isinstance(x, bool) or not 0 < float(x) < 1e15:
        raise ValueError()
    return float(x)


async def twelve_history(listing_key, start, end):
    from live_market import MIC, SYMBOL, TD, venue_matches

    mic, _, ticker = listing_key.partition(":")
    if not MIC.fullmatch(mic) or not SYMBOL.fullmatch(ticker):
        raise ValueError("Invalid history listing")
    params = {"symbol": ticker, "interval": "1day", "start_date": start, "end_date": end,
              "outputsize": 1200, "adjust": "all", "apikey": providers.config("TWELVE_DATA_API_KEY")}
    # Twelve Data accepts Nasdaq segments in the filter. Resolve the
    # operating MIC from returned metadata instead of guessing the segment.
    if mic != "XNAS":
        params["mic_code"] = mic
    payload = await providers.fetch(TD + "time_series", params)
    meta = payload["meta"]
    if meta["symbol"] != ticker or meta["currency"] != "USD" or meta["interval"] != "1day" or not venue_matches(mic, meta["mic_code"]):
        raise ValueError("History does not match the requested USD listing")
    rows = {}
    values = payload["values"]
    if not isinstance(values, list) or not 1 <= len(values) <= 1200:
        raise ValueError("Invalid daily history length")
    for row in values:
        day = date.fromisoformat(row["datetime"]).isoformat()
        if not start <= day <= end or day in rows:
            raise ValueError("Invalid daily observation date")
        rows[day] = {"price": number(row["close"])}
    return rows


async def fetch_history(source, symbol, start, end):
    if source == "Twelve Data":
        return await twelve_history(symbol, start, end)
    rows = {}
    if source == "CoinGecko":
        payload = await providers.fetch(
            f"https://api.coingecko.com/api/v3/coins/{symbol}/market_chart",
            {"days": 365, "vs_currency": "usd"},
            {"x-cg-demo-api-key": providers.config("COINGECKO_API_KEY")},
        )
        for ms, price in payload["prices"]:
            instant = datetime.fromtimestamp(ms / 1000, UTC)
            if instant.hour or instant.minute or instant.second or instant.microsecond:
                continue  # Exclude the trailing live quote.
            day = instant.date().isoformat()
            if start <= day <= end:
                if day in rows and rows[day]["price"] != number(price):
                    raise ValueError()
                rows[day] = {"price": number(price)}
    else:
        payload = await providers.fetch(
            "https://eodhd.com/api/eod/" + symbol,
            {
                "api_token": providers.config("EODHD_API_KEY"),
                "from": start,
                "to": end,
                "fmt": "json",
            },
        )
        for row in payload:
            day = date.fromisoformat(row["date"]).isoformat()
            if start <= day <= end:
                bar = {
                    "price": number(
                        row["close"]
                        if symbol.endswith(".FOREX")
                        else row["adjusted_close"]
                    )
                }
                for field in ("open", "high", "low", "close"):
                    if row.get(field) is not None:
                        bar[field] = number(row[field])
                if row.get("volume") is not None:
                    volume = float(row["volume"])
                    if not math.isfinite(volume) or volume < 0:
                        raise ValueError()
                    bar["volume"] = volume
                if (
                    "high" in bar
                    and "low" in bar
                    and not all(
                        bar["low"] <= bar[f] <= bar["high"]
                        for f in ("open", "close", "low")
                        if f in bar
                    )
                ):
                    raise ValueError()
                if day in rows and rows[day] != bar:
                    raise ValueError()
                rows[day] = bar
    if not rows:
        raise ValueError()
    return rows


def history_series(record, source, symbol, today):
    """Validate cached/provider identity and timestamps; only completed dates."""
    if record.get("source") != source or record.get("symbol") != symbol:
        raise ValueError("History identity mismatch")
    retrieval = record.get("retrieved")
    if not isinstance(retrieval,str):
        raise ValueError("Missing retrieval date")
    acquired = datetime.fromisoformat(retrieval)
    if len(retrieval)==10:
        if acquired.date()>datetime.now(UTC).date():
            raise ValueError("Future retrieval date")
    elif acquired.tzinfo is None or acquired>datetime.now(UTC):
        raise ValueError("Invalid retrieval timestamp")
    bars=record["bars"]
    result={}
    for d,bar in bars.items():
        parsed=date.fromisoformat(d)
        if parsed.isoformat()!=d or parsed>=today:
            raise ValueError("Uncompleted or invalid history date")
        result[d]=number(bar["price"])
    if not result:
        raise ValueError("Empty history")
    return result


HISTORY_WINDOWS = {"1w": 7, "1m": 30, "3m": 91, "6m": 182, "1y": 365, "3y": 1095}


def price_window(series, start, end, annualization):
    """Use completed prices near the requested boundaries; expose actual dates."""
    tolerance = 1 if annualization == 365 else 5
    before = max((d for d in series if d <= start), default="")
    if before and (date.fromisoformat(start) - date.fromisoformat(before)).days <= tolerance:
        start = before
    dates = sorted(d for d in series if start <= d <= end)
    if len(dates) < 2:
        return {"status": "insufficient_evidence"}
    days = list(map(date.fromisoformat, dates))
    if (
        (days[0] - date.fromisoformat(start)).days > tolerance
        or (date.fromisoformat(end) - days[-1]).days > tolerance
        or any((b - a).days > tolerance for a, b in zip(days, days[1:]))
    ):
        return {"status": "insufficient_evidence", "reason": "incomplete_window"}
    prices = np.asarray([series[d] for d in dates])
    daily = prices[1:] / prices[:-1] - 1
    largest_move=int(np.argmax(np.abs(daily)))
    low, high = float(prices.min()), float(prices.max())
    return {
        "status": "success", "start": dates[0], "end": dates[-1],
        "observations": len(dates), "return_fraction": float(prices[-1] / prices[0] - 1),
        "max_drawdown": float((prices / np.maximum.accumulate(prices) - 1).min()),
        "distance_from_high": float(prices[-1] / high - 1), "low": low, "high": high,
        "realized_volatility": float(np.std(daily, ddof=1) * np.sqrt(annualization)) if len(daily) >= 20 else None,
        "daily_returns":len(daily),"annualization":annualization,
        "largest_daily_move":dict(start=dates[largest_move],end=dates[largest_move+1],return_fraction=float(daily[largest_move])),
    }


def price_history(record, series, stale, span, years=(), benchmark=None, benchmark_source=None):
    source, symbol = record["source"], record["symbol"]
    annualization = 365 if source == "CoinGecko" else 252
    dates = sorted(series)
    as_of = date.fromisoformat(dates[-1])
    windows = {}
    for label, days in HISTORY_WINDOWS.items():
        if days <= span:
            windows[label] = price_window(series, (as_of - timedelta(days=days)).isoformat(), str(as_of), annualization)
    for year in years:
        windows[str(year)] = price_window(series, f"{year}-01-01", f"{year}-12-31", annualization)
    if benchmark:
        for row in windows.values():
            if row["status"] != "success" or not {row["start"], row["end"]} <= benchmark.keys():
                continue
            row["benchmark_return"] = benchmark[row["end"]] / benchmark[row["start"]] - 1
            row["excess_return"] = row["return_fraction"] - row["benchmark_return"]
    sample = price_window(series, dates[0], dates[-1], annualization)
    return dict(
        status="stale" if stale else "success", stale=stale, source=source, source_symbol=symbol,
        currency="USD", method="crypto_usd_price" if source == "CoinGecko" else "adjusted_close",
        retrieved_at=record["retrieved"], as_of=dates[-1], coverage_start=dates[0], annualization=annualization,
        first={"at": dates[0], "price": series[dates[0]]}, last={"at": dates[-1], "price": series[dates[-1]]},
        observations=len(dates), return_fraction=sample.get("return_fraction"), max_drawdown=sample.get("max_drawdown"),
        benchmark={"symbol": "SPY", "source": benchmark_source, "method": "adjusted_close"} if benchmark else None,
        windows=windows,
    )


def standalone_scenario(record, series, months):
    from quant import bootstrap

    daily_calendar = record["source"] == "CoinGecko"
    dates = sorted(series)
    end = date.fromisoformat(dates[-1])
    sample_dates = [d for d in dates if d >= str(end - timedelta(days=365))]
    sample_days = list(map(date.fromisoformat, sample_dates))
    max_gap = 1 if daily_calendar else 5
    if len(sample_days) < 60 or any((b - a).days > max_gap for a, b in zip(sample_days, sample_days[1:])):
        return {"status": "insufficient_evidence", "reason": "incomplete_daily_sample"}
    prices = np.asarray([series[d] for d in sample_dates])
    returns = (prices[1:] / prices[:-1] - 1).reshape(-1, 1)
    annualization = 365 if daily_calendar else 252
    horizon = round(months * annualization / 12)
    settings = dict(days=horizon, paths=2000, seed=42)
    primary = bootstrap([1.0], returns, 1.0, block=20, **settings)
    sensitivity = bootstrap([1.0], returns, 1.0, block=5, **settings)
    return dict(
        status="success", currency="USD", source=record["source"], source_symbol=record["symbol"],
        return_basis="crypto_usd_price" if daily_calendar else "adjusted_close",
        sample={"start": sample_dates[0], "end": sample_dates[-1], "daily_returns": len(returns), "retrieved_at": record["retrieved"]},
        horizon_months=months, horizon_sessions=horizon, annualization=annualization, paths=2000, seed=42,
        block_sessions=20, method="historical_block_bootstrap",
        terminal_returns={key: row[-1] - 1 for key, row in zip(("p10", "p50", "p90"), primary["quantiles"])},
        probability_of_loss=primary["terminal_loss_fraction"],
        sensitivity={"block_sessions": 5, "probability_of_loss": sensitivity["terminal_loss_fraction"]},
        assumption="Equal-probability historical blocks with empirical drift; normalized buy and hold; no fees, taxes or event shock; conditional sample, not a forecast",
    )


async def history(source, symbol, today, span=365):
    uid = f"{VERSION}:{source}:{symbol}"
    if span != 365:
        uid += f":{span}"
    prior = store.get_record("live_bars", uid)
    end = (today - timedelta(days=1)).isoformat()
    start = (today - timedelta(days=span)).isoformat()
    if prior:
        try:
            # Cache can be reused on weekend/holiday within the same checked
            # day. No masking an overdue observation or wrong instrument.
            history_series(prior,source,symbol,today)
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError):
            prior=None
    old = prior["bars"] if prior else {}
    if prior and prior["checked"] == str(today):
        age=(today-date.fromisoformat(max(old))).days
        return prior, age > (2 if source=="CoinGecko" else 5)
    try:
        # Use a 14-day overlap to detect restatements around splits/dividends.
        since = (
            max(start, str(date.fromisoformat(max(old)) - timedelta(days=14)))
            if old and source == "EODHD"
            else start
        )
        fresh = await fetch_history(source, symbol, since, end)
        if old and max(fresh) < max(old):
            return prior, True
        if old and source == "EODHD":
            overlap = old.keys() & fresh.keys()
            if not overlap or any(
                old[d]["price"] != fresh[d]["price"] for d in overlap
            ):
                fresh = await fetch_history(source, symbol, start, end)
            else:
                fresh = {
                    **{k: v for k, v in old.items() if start <= k < since},
                    **fresh,
                }
        if old and (
            max(fresh) < max(old) or len(fresh) < 0.8 * sum(d >= start for d in old)
        ):
            return prior, True
        record = {
            "bars": fresh,
            "source": source,
            "symbol": symbol,
            "checked": str(today),
            "retrieved": datetime.now(UTC).isoformat(),
            "version": VERSION,
        }
        store.archive("live_bars", {uid: record})
        return record, False
    except (
        providers.IntegrationUnavailable,
        ValueError,
        TypeError,
        KeyError,
        OverflowError,
        OSError,
    ):
        if not prior:
            raise
        return prior, True


def ranks(x):
    return [
        None
        if j < 80
        else float(
            100 * np.mean(x[max(20, j - 252) : j] < v)
            + 50 * np.mean(x[max(20, j - 252) : j] == v)
        )
        for j, v in enumerate(x)
    ]


def emotion(p):
    wealth = np.cumprod(1 + p)
    draw = wealth / np.maximum.accumulate(np.r_[1.0, wealth])[1:] - 1
    momentum = np.expm1(np.convolve(np.log1p(p), np.ones(21), mode="full")[: len(p)])
    downside = np.sqrt(
        np.convolve(np.minimum(p, 0) ** 2, np.ones(21) / 21, mode="full")[: len(p)]
    )
    stress, trend, depth = map(ranks, (downside, momentum, draw))
    score = [
        None if s is None else round((100 - s + t + d) / 3, 3)
        for s, t, d in zip(stress, trend, depth)
    ]
    return {
        "stress": stress,
        "sentiment": score,
        "drawdown": draw.tolist(),
        "components": {
            "momentum": trend[-1],
            "drawdown": depth[-1],
            "downside": stress[-1],
        },
    }


def correlation(r):
    sd = r.std(axis=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        z = (r - r.mean(axis=0)) / sd
        z[:, sd < 1e-12] = np.nan
        return (z.T @ z / len(r)).clip(-1, 1)


def diversity(r, w):
    active = w > 0
    subset = r[:, active]
    w = w[active]
    falling = subset[subset @ w < 0]
    normal = correlation(subset)
    tail = correlation(falling) if len(falling) >= 20 else None
    if not np.isfinite(normal).all():
        return None, None
    a = 1 - w @ np.abs(normal) @ w
    b = (
        1 - w @ np.abs(tail) @ w
        if tail is not None and np.isfinite(tail).all()
        else None
    )
    return round(float(100 * (a if b is None else 0.7 * a + 0.3 * b)), 4), {
        "full": float(a),
        "downside": None if b is None else float(b),
    }


def matrix(c):
    return [[float(v) if np.isfinite(v) else None for v in row] for row in c]


def fear(r, w, series):
    # Weighted share below the price 21 common observations ago.
    breadth = float(100 * w @ (np.prod(1 + r[-21:], axis=0) < 1))
    parts = series["components"]
    values = {
        "downside": parts["downside"],
        "breadth": breadth,
        "drawdown": None if parts["drawdown"] is None else 100 - parts["drawdown"],
        "momentum": None if parts["momentum"] is None else 100 - parts["momentum"],
    }
    return dict(
        score=round(sum(values.values()) / 4, 2)
        if None not in values.values()
        else None,
        components=values,
    )


def replay(days, daily):
    """Compound fixed-weight returns between observed closes, never extrapolate."""
    from bisect import bisect_right

    dates = [date.fromisoformat(d) for d in days]
    cumulative = np.cumsum(np.log1p(daily))
    windows = []
    for end, day in enumerate(dates):
        target = day - timedelta(days=90)
        start = bisect_right(dates, target) - 1
        if start < 0 or (target - dates[start]).days > 5:
            continue
        change = float(np.expm1(cumulative[end] - cumulative[start]))
        windows.append(dict(start=days[start], end=days[end], change=change))
    if len(windows) < 30:
        return {"count": len(windows)}
    low, middle, high = np.quantile([x["change"] for x in windows], [.25, .5, .75])
    return dict(count=len(windows), low=float(low), median=float(middle), high=float(high),
                worst=min(windows, key=lambda x: x["change"]),
                best=max(windows, key=lambda x: x["change"]))


def portfolio_key(portfolios):
    return hashlib.sha256(json.dumps(portfolios, sort_keys=True).encode()).hexdigest()


def summarize(r, ids, registry, weights, days, annual):
    if not set(weights) <= set(ids) or len(ids) != len(set(ids)) or len(days) != len(r):
        raise ValueError("Invalid aligned portfolio")
    w, r = validated_panel([weights.get(i, 0.0) for i in ids], r)
    p = r @ w
    cov = LedoitWolf().fit(r).covariance_ * annual
    volatility = float(np.sqrt(max(0.0, w @ cov @ w)))
    marginal = cov @ w / volatility if volatility > 1e-12 else None
    contributions = w * marginal if marginal is not None else None
    shares = (
        np.abs(contributions) / sum(abs(contributions))
        if contributions is not None
        else None
    )
    eig, vec = np.linalg.eigh(np.atleast_2d(np.cov(r, rowvar=False)))
    bets = eig.clip(min=0) * (vec.T @ w) ** 2
    groups = []
    for j, e in enumerate(eig):
        if j and np.isclose(e, eig[j - 1], rtol=1e-8, atol=1e-18):
            groups[-1] += bets[j]
        else:
            groups.append(bets[j])
    exposures = {}
    for key in ("country", "sector", "kind", "currency"):
        mix = {}
        for uid, weight in weights.items():
            label = registry[uid].get(key) or "unknown"
            mix[label] = mix.get(label, 0.0) + weight
        exposures[key] = mix
    series = emotion(p)
    benchmark = next((i for i, k in enumerate(ids) if k == "SPY"), None)
    beta = None
    if benchmark is not None and r[:, benchmark].std() > 1e-12:
        b = r[:, benchmark]
        beta = float(np.cov(p, b)[0, 1] / b.var(ddof=1))
    score, parts = diversity(r, w)
    negative = r[p < 0]
    portfolio_corr = matrix(correlation(np.column_stack([r, p])))[-1][:-1]
    tail = r[p <= np.quantile(p, 0.10)]
    halves = np.array_split(p, 2)
    metrics = {
        "factor_risk": [float(x / sum(groups)) for x in reversed(groups)]
        if sum(groups) > 1e-18
        else [],
        "half_volatility": [float(x.std(ddof=1) * math.sqrt(annual)) for x in halves],
        "stress_correlations": matrix(correlation(tail))
        if len(tail) >= 20 and np.ptp(p) > 1e-12
        else None,
        "beta_vs_spy": beta,
        "volatility": volatility,
        "capital_hhi": float(w @ w),
        "largest_position": float(w.max()),
        "top3_concentration": float(np.sort(w)[-3:].sum()),
        "top5_concentration": float(np.sort(w)[-5:].sum()),
        "standalone_volatility": np.sqrt(np.maximum(np.diag(cov),0)).tolist(),
        "diversification_ratio": float(w @ np.sqrt(np.maximum(np.diag(cov),0)) / volatility) if volatility > 1e-12 else None,
        "percentage_risk_contribution": (contributions / volatility).tolist() if contributions is not None else None,
        "risk_hhi_basis": "absolute_signed_euler_contributions",
        "effective_holdings": float(1 / (w @ w)),
        "effective_bets": float(sum(groups) ** 2 / np.dot(groups, groups))
        if sum(groups) > 1e-18
        else None,
        "contributions": contributions.tolist() if contributions is not None else None,
        "marginal": marginal.tolist() if marginal is not None else None,
        "risk_hhi": float(shares @ shares) if shares is not None else None,
        "correlation": matrix(correlation(r)),
        "portfolio_correlation": portfolio_corr,
        "downside_correlation": matrix(correlation(negative))
        if len(negative) >= 20
        else None,
        "exposures": exposures,
        "drawdown": min(series["drawdown"]),
        "es": historical_tail(p)["es"],
        "downside": float(np.sqrt(annual * np.mean(np.minimum(p, 0) ** 2))),
        "worst": float(p.min()),
        "worst_date": days[int(p.argmin())],
        "stress_score": series["stress"][-1],
        "fear": fear(r, w, series),
        "sentiment_proxy": series["sentiment"][-1],
        "diversification_score": score,
        "diversification_components": parts,
    }
    metrics.update(signals.diagnostic(r, w, ids, days, p, annual, cov, exposures))
    rolling = [
        {"date": days[k - 1], "score": diversity(r[k - 60 : k], w)[0]}
        for k in range(60, len(p) + 1, 21)
    ]
    return {
        "weights": weights,
        "replay": replay(days, p),
        "metrics": metrics,
        "charts": dict(
            dates=days,
            daily_returns=p.tolist(),
            index=(100 * np.cumprod(1 + p)).tolist(),
            diversification=rolling,
            **series,
        ),
    }


def compute(series, weights, after, registry, today):
    panel = aligned_returns(series, str(today - timedelta(days=1)))
    return compute_panel(panel, weights, after, registry)


def compute_panel(panel, weights, after, registry):
    """Reuse the exact aligned panel for risk and optimization; never re-fetch."""
    ids, days = panel["assets"], panel["dates"]
    if len(days) < 60 or panel["quality"]["largest_gap"] > 10:
        raise ValueError()
    r = np.array(panel["returns"])
    annual = 365 if all(registry[i]["kind"] == "crypto" for i in ids) else 252
    report = summarize(r, ids, registry, weights, days, annual)
    report.update(
        assets=ids,
        as_of=days[-1],
        observations=len(days),
        annualization=annual,
        quality=panel["quality"],
        start=panel["start"],
        annualization_basis="crypto_calendar_365" if annual == 365 else "common_equity_observations_252",
    )
    report["sentiment_groups"] = signals.breadth(r, ids, registry, days, emotion)
    report["individual"] = {
        uid: {
            "recent_index": (100 * np.cumprod(np.r_[1.0, 1 + col[-21:]])).tolist(),
            "returns": {str(n): signals.change(col, n) for n in (1, 5, 20, 60, 252)},
            "volatility": float(col.std(ddof=1) * math.sqrt(annual)),
            "stress_score": (features := emotion(col))["stress"][-1],
            "sentiment_proxy": features["sentiment"][-1],
            "drawdown": min(features["drawdown"]),
        }
        for uid, col in zip(ids, r.T)
    }
    if after is None and len(ids) > 1:
        # Fixed, predeclared sensitivity check, no in-sample optimization.
        leader = max(ids, key=weights.get)
        excess = weights[leader] - 1 / len(ids)
        if excess > 1e-8:
            shift = min(0.05, excess)
            alternative = {
                k: v - shift if k == leader else v + shift / (len(ids) - 1)
                for k, v in weights.items()
            }
            changed = summarize(r, ids, registry, alternative, days, annual)
            report["sensitivity"] = dict(
                leader=leader,
                shift=shift,
                weights=alternative,
                metrics=changed["metrics"],
            )
    if after is not None:
        report["after"] = summarize(r, ids, registry, after, days, annual)
        report["comparison"] = signals.compare(report)
        report["delta"] = {
            key: report["after"]["metrics"][key] - report["metrics"][key]
            for key in (
                "volatility",
                "var_95",
                "downside",
                "sharpe_zero",
                "sortino_zero",
                "capital_hhi",
                "drawdown",
                "risk_hhi",
                "diversification_score",
                "es",
            )
            if report["after"]["metrics"][key] is not None
            and report["metrics"][key] is not None
        }
    json.dumps(report, allow_nan=False)
    return report


async def analyze(weights: dict[str, float], registry: dict, after=None):
    today = datetime.now(UTC).date()
    result = {"status": "invalid", "currency": "USD", "methodology": METHOD}
    try:
        portfolios = [weights] if after is None else [weights, after]
        for w in portfolios:
            if (
                not isinstance(w, dict)
                or not w
                or len(w) > 50
                or any(
                    isinstance(v, bool)
                    or not isinstance(v, (float, int))
                    or not 0 <= v <= 1
                    for v in w.values()
                )
                or not math.isclose(sum(w.values()), 1, abs_tol=1e-8)
            ):
                return result
        ids = sorted(set.union(*(set(w) for w in portfolios)))
        pairs = [mapping(registry[k]) for k in ids]
        if len(ids) > 50 or len(set(pairs)) != len(ids):
            return result
    except (TypeError, KeyError, ValueError, AttributeError):
        return dict(result, reason="unsupported_listing_or_currency")
    answers = await asyncio.gather(
        *(history(*pair, today) for pair in pairs), return_exceptions=True
    )
    failed = [k for k, answer in zip(ids, answers) if isinstance(answer, Exception)]
    if failed:
        return dict(result, status="provider_unavailable", missing=failed)
    series = {}
    sources = {}
    stale = False
    for uid, pair, (record, fallback) in zip(ids, pairs, answers):
        try:
            series[uid] = history_series(record,*pair,today)
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError):
            return dict(result,status="insufficient_evidence",missing=[uid],reason="history_provenance_invalid")
        last = max(series[uid])
        age = (today - date.fromisoformat(last)).days
        is_old = fallback or age > (2 if record["source"] == "CoinGecko" else 5)
        stale |= is_old
        source_bars = record["bars"]
        volumes = [source_bars[d].get("volume") for d in sorted(source_bars)[-21:]]
        relative = None
        if (
            len(volumes) == 21
            and all(v is not None for v in volumes)
            and sum(volumes[:-1]) > 0
        ):
            relative = volumes[-1] / (sum(volumes[:-1]) / 20)
        recent = [source_bars[d] for d in sorted(source_bars)[-20:]]
        turnover = [
            b["volume"] * b["close"]
            for b in recent
            if b.get("volume") is not None and b.get("close")
        ]
        sources[uid] = {
            "median_turnover_usd": float(np.median(turnover))
            if len(turnover) == 20 and np.isfinite(turnover).all()
            else None,
            "relative_volume_20": relative,
            "source": record["source"],
            "symbol": record["symbol"],
            "retrieved": record["retrieved"],
            "return_basis": "adjusted_close" if record["source"]=="EODHD" else "crypto_usd_price",
            "data_hash":hashlib.sha256(json.dumps(series[uid],sort_keys=True,allow_nan=False).encode()).hexdigest(),
            "last": last,
            "stale": is_old,
        }
    result["sources"] = sources
    key = portfolio_key(portfolios)
    digest = hashlib.sha256(
        json.dumps(
            [
                METHOD,
                series,
                sources,
                {
                    k: {
                        f: registry[k].get(f)
                        for f in ("country", "sector", "kind", "currency")
                    }
                    for k in ids
                },
            ],
            sort_keys=True,
        ).encode()
    ).hexdigest()
    cached = store.get_record("live_features", key)
    if cached and cached.get("input_id") == digest:
        return cached
    result["input_id"] = digest
    try:
        report = await asyncio.to_thread(
            compute, series, weights, after, registry, today
        )
    except (ValueError, ArithmeticError, np.linalg.LinAlgError):
        return dict(result, status="insufficient_evidence")
    stale |= (today - date.fromisoformat(report["as_of"])).days > 5
    report["quality"]["mixed_calendar"] = (
        len({v["source"] for v in sources.values()}) > 1
    )
    report["quality"]["asynchronous_closes"] = True
    result.update(
        report,
        status="stale" if stale else "success",
        computed_at=datetime.now(UTC).isoformat(),
    )
    store.archive("live_features", {key: result})
    if after is None:
        regimes.save_features(result)
    return result


def screen(weights, registry, today):
    """Compare a 5% shift on a fixed common sample using locally cached series."""
    cached = {
        (x["source"], x["symbol"]): x
        for x in store.records("live_bars", limit=500)
        if x.get("version") == VERSION
    }

    def prices(key):
        rec = cached[mapping(registry[key])]
        if (today - date.fromisoformat(max(rec["bars"]))).days > 5:
            raise ValueError()
        return {day: b["price"] for day, b in rec["bars"].items()}

    try:
        base = {k: prices(k) for k in weights}
        mapped = {mapping(registry[k]) for k in weights}
        panel = aligned_returns(base, str(today - timedelta(days=1)))
        if len(panel["dates"]) < 60 or panel["quality"]["largest_gap"] > 10:
            raise ValueError()
    except (ValueError, TypeError, KeyError):
        return dict(status="insufficient_evidence", items=[])
    targets = {}
    for field in ("country", "sector", "kind"):
        groups = {}
        for k, w in weights.items():
            value = registry[k].get(field)
            if value and value != "unknown":
                groups[value] = groups.get(value, 0) + w
        for value, w in groups.items():
            if w > 0.5:
                targets[field] = value
    results = []
    tested = 0
    if targets:
        for k, item in sorted(registry.items()):
            if k in weights or item.get("activity", "active") != "active":
                continue
            gaps = [
                f
                for f, v in targets.items()
                if item.get(f) and item[f] not in ("unknown", v)
            ]
            if not gaps:
                continue
            try:
                symbol = mapping(item)
                if symbol in mapped:
                    continue
                candidate = prices(k)
                combined = aligned_returns(
                    {**base, k: candidate}, str(today - timedelta(days=1))
                )
                if combined["dates"] != panel["dates"] or not np.array_equal(
                    np.array(combined["returns"])[:, :-1], panel["returns"]
                ):
                    continue
                r = np.asarray(combined["returns"])
                ids = combined["assets"]
                w = np.array([weights.get(i, 0.0) for i in ids])
                alt = w * 0.95
                alt[ids.index(k)] = 0.05
                before, parts = diversity(r, w)
                after, new = diversity(r, alt)
                tested += 1
                if (
                    before is None
                    or after is None
                    or after <= before
                    or (parts["downside"] is None) != (new["downside"] is None)
                ):
                    continue
                results.append(
                    dict(
                        asset=k,
                        gaps=gaps,
                        delta=round(after - before, 4),
                        daily_vol_delta=float(
                            (r @ alt).std(ddof=1) - (r @ w).std(ddof=1)
                        ),
                    )
                )
                mapped.add(symbol)
            except (ValueError, KeyError, TypeError):
                continue
            if tested >= 100:
                break
    return dict(
        status="success",
        targets=targets,
        tested=tested,
        items=sorted(results, key=lambda x: -x["delta"])[:5],
    )
