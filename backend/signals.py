"""Descriptive risk diagnostics. All returns and weights in fractions."""

import math
import numpy as np
from quant import historical_tail


def change(series, n):
    if len(series) < n:
        return None
    return float(np.prod(1 + series[-n:]) - 1)


def regime(p, days):
    # Rank only completed windows prior to t. No centered or full-sample scaling.
    history = []
    vols = []
    for i in range(19, len(p)):
        vol = float(np.std(p[i - 19 : i + 1], ddof=1))
        if len(vols) >= 60:
            past = np.asarray(vols[-252:])
            rank = float(np.mean(past < vol) + 0.5 * np.mean(past == vol))
            trend = change(p[: i + 1], 60)
            history.append(
                dict(
                    date=days[i],
                    volatility_rank=rank,
                    return_60=trend,
                    trend="up" if trend > 0 else "down" if trend < 0 else "flat",
                    volatility="high"
                    if rank >= 0.8
                    else "low"
                    if rank <= 0.2
                    else "typical",
                    reference=len(past),
                )
            )
        vols.append(vol)
    return dict(
        status="descriptive_only" if history else "insufficient_history",
        latest=history[-1] if history else None,
        history=history,
        method="trailing-20-60-v1",
    )


def diagnostic(r, w, ids, days, p, annual, cov, exposures):
    daily = float(p.std(ddof=1))
    downside = float(np.mean(np.minimum(p, 0) ** 2) ** 0.5)
    tail = historical_tail(p)
    concentration = {}
    for dimension, mix in exposures.items():
        known = {label: v for label, v in mix.items() if label != "unknown" and v > 0}
        leader = max(known, key=known.get) if known else None
        concentration[dimension] = dict(
            coverage=sum(known.values()),
            largest=leader,
            weight=known.get(leader),
            hhi_known_lower_bound=sum(v * v for v in known.values()),
            test_outside=leader if known.get(leader, 0) > 0.5 else None,
        )
    rolling = []
    for end in range(60, len(days) + 1):
        block = r[end - 60 : end]
        subset = block[:, w > 0]
        avg = None
        if subset.shape[1] > 1 and np.all(subset.std(axis=0) > 1e-12):
            c = np.corrcoef(subset.T)
            avg = float(c[np.triu_indices(len(c), 1)].mean())
        rolling.append(
            dict(
                date=days[end - 1],
                mean_pair_correlation=avg,
                volatility=float(p[end - 60 : end].std(ddof=1) * math.sqrt(annual)),
            )
        )
    return dict(
        covariance=cov.tolist(),
        var_95=tail["var"],
        tail_count=tail["tail_count"],
        tail_mass=tail["tail_mass"],
        loss_method=tail,
        sharpe_zero=float(p.mean() / daily * math.sqrt(annual))
        if daily > 1e-12
        else None,
        sortino_zero=float(p.mean() / downside * math.sqrt(annual))
        if downside > 1e-12
        else None,
        concentration=concentration,
        rolling_60=rolling,
        regime=regime(p, days),
        returns={str(n): change(p, n) for n in (1, 5, 20, 60, 252)},
    )


def breadth(r, ids, registry, days, emotion):
    groups = {"equity": [], "crypto": []}
    for i, key in enumerate(ids):
        row = registry[key]
        groups.setdefault(row["kind"], []).append(i)
        if row.get("sector"):
            groups.setdefault("sector:" + row["sector"], []).append(i)
    result = {}
    for name, columns in groups.items():
        if not columns:
            result[name] = {"status": "missing", "score": None}
            continue
        prices = r[:, columns]
        proxy = emotion(prices.mean(axis=1))
        scores = proxy["sentiment"]
        score = scores[-1]
        result[name] = dict(
            status="descriptive_only" if score is not None else "insufficient_history",
            score=score,
            history=scores,
            change_5=score - scores[-6] if scores[-6] is not None else None,
            inputs=proxy["components"],
            positive_share=float(np.mean(prices[-1] > 0)),
            assets=[ids[i] for i in columns],
            sample=len(days),
            as_of=days[-1],
            scope="equal_weight_sample_only",
            method="price_proxy_v1",
        )
    return result


def compare(report):
    pre, post = report["metrics"], report["after"]["metrics"]
    result = {}
    for dimension, a in pre["exposures"].items():
        b = post["exposures"][dimension]
        result[dimension] = {
            k: b.get(k, 0) - a.get(k, 0) for k in sorted(a.keys() | b.keys())
        }
    day = pre["worst_date"]
    return dict(
        exposures=result,
        contribution_delta=[
            b - a for a, b in zip(pre["contributions"], post["contributions"])
        ]
        if pre["contributions"] is not None and post["contributions"] is not None
        else None,
        stress_replay=dict(
            date=day,
            before=pre["worst"],
            after=report["after"]["charts"]["daily_returns"][
                report["charts"]["dates"].index(day)
            ],
        ),
    )
