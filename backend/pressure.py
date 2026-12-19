"""Current cross-source pressure; never project current-vintage inputs backwards."""

from datetime import datetime, UTC, timedelta
import os, hashlib, json, math
import numpy as np
import live_context, regimes, store


def macro(code):
    item = regimes.latest(code, store.get_record("macro_v1", code))
    if item["status"] != "success":
        return None
    series = item["values"]
    dates = sorted(series)[-253:]
    if len(dates) < 61:
        return None
    x = np.array([series[d] for d in dates], dtype=float)
    before = x[:-1]
    center = np.median(before)
    mad = np.median(abs(before - center))
    z = float(np.clip((x[-1] - center) / (1.4826 * mad), -5, 5)) if mad > 0 else None
    return dict(
        rank=float(100 * np.mean((before < x[-1]) + 0.5 * (before == x[-1]))),
        robust_z=z,
        date=dates[-1],
        n=len(before),
    )


def news(weights, registry, now):
    index = live_context._index(registry)
    samples = {}
    sources = set()
    for row in store.records(live_context.ARCHIVE, limit=500):
        stamp = datetime.fromisoformat(row["published"])
        if (
            not now - timedelta(days=7) <= stamp <= now
            or datetime.fromisoformat(row["acquired"]) > now
        ):
            continue
        event = live_context._exposure(row, weights, registry, index, [])
        scores = {
            k: v
            for k, v in event["entity_sentiment"].items()
            if weights.get(k, 0) > 0 and -1 <= v <= 1
        }
        if not scores:
            continue
        key = " ".join(row["title"].casefold().split())
        if key in samples:
            continue
        sources.add(row["source"])
        mass = sum(weights[k] for k in scores)
        samples[key] = (
            sum(v * weights[k] for k, v in scores.items()) / mass,
            mass * 2 ** (-(now - stamp).total_seconds() / 172800),
        )
    den = sum(w for _, w in samples.values())
    score = (
        50 * (1 - sum(v * w for v, w in samples.values()) / den)
        if len(samples) >= 5 and len(sources) >= 2 and den > 0
        else None
    )
    return dict(score=score, count=len(samples), sources=len(sources))


def combine(parts, weights):
    available = {k: v for k, v in parts.items() if v is not None}
    coverage = sum(weights[k] for k in available) / sum(weights.values())
    if coverage < 0.7 or "price" not in available or len(available) < 2:
        return None, coverage
    return round(
        sum(weights[k] * v for k, v in available.items())
        / sum(weights[k] for k in available),
        2,
    ), coverage


def assess(report, weights, registry, book):
    now = datetime.now(UTC)
    headlines = news(weights, registry, now)
    indicators = {k: macro(k) for k in ("VIXCLS", "BAMLH0A0HYM2", "NFCI")}
    available = [v["rank"] for v in indicators.values() if v]
    parts = dict(
        price=report["metrics"]["fear"]["score"],
        news=headlines["score"],
        macro=float(np.median(available)) if len(available) >= 2 else None,
    )
    try:
        allocation = {
            k: float(os.getenv("FEAR_WEIGHT_" + k.upper(), v))
            for k, v in dict(price=50, news=25, macro=25).items()
        }
        if not all(0 < x <= 100 for x in allocation.values()):
            raise ValueError()
    except ValueError:
        return dict(status="invalid_weights")
    score, coverage = combine(parts, allocation)
    equal, _ = combine(parts, dict(price=1, news=1, macro=1))
    row = dict(
        version="pressure-2",
        at=now.isoformat(),
        scope="portfolio",
        price_date=report["as_of"],
        components=parts,
        weights=allocation,
        score=score,
        equal=equal,
        coverage=coverage,
        news=headlines,
        indicators=indicators,
        status="partial" if coverage < 1 else "success",
    )
    key = "pressure_v2:" + book
    digest = hashlib.sha256(
        json.dumps(
            [parts, allocation, weights, report["as_of"]], sort_keys=True
        ).encode()
    ).hexdigest()
    uid = str(now.date()) + ":" + digest
    prior = store.get_record(key, uid)
    if not prior:
        store.archive(key, {uid: row})
    points = {}
    for entry in store.records(key, limit=365):
        if (
            entry["score"] is not None
            and entry["weights"] == allocation
            and (entry["components"]["news"] is None) == (parts["news"] is None)
            and (entry["components"]["macro"] is None) == (parts["macro"] is None)
        ):
            points.setdefault(entry["at"][:10], entry["score"])
    row["history"] = [dict(day=k, value=v) for k, v in sorted(points.items())]
    return row
