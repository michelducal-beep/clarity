import numpy as np


def historical_analogues(events, event_type, asset, horizon, as_of):
    # Caller supplies verified, benchmark-adjusted returns and point-in-time dates.
    matches = [
        e
        for e in events
        if e["type"] == event_type
        and e["asset"] == asset
        and e["horizon"] == horizon
        and e["outcome_date"] < as_of
    ]
    values = np.asarray([e["abnormal_return"] for e in matches], dtype=float)
    if len(values) < 10 or not np.isfinite(values).all():
        return {
            "status": "insufficient_evidence",
            "count": len(values),
            "estimate": None,
        }
    return {
        "status": "descriptive_only",
        "count": len(values),
        "median": float(np.median(values)),
        "mean": float(values.mean()),
        "range_10_90": np.quantile(values, [0.1, 0.9]).tolist(),
        "warning": "Historical sample, not calibrated forecast or causal estimate",
    }


def map_assets(mentioned, edges):
    # Only explicit verified direct links, no causal inference from correlations.
    result = {a: {"kind": "direct", "evidence": "article mention"} for a in mentioned}
    for edge in edges:
        if (
            edge.get("verified")
            and edge.get("source") in mentioned
            and edge.get("evidence")
            and edge["target"] not in result
        ):
            result[edge["target"]] = {
                "kind": "indirect",
                "evidence": edge["evidence"],
                "relationship": edge["relationship"],
            }
    return result


def event_study(series, benchmark, indices, horizon=5):
    """Measured from the first close after the event. Reserve last 20% for validation."""
    split = int(0.8 * len(series))
    samples = []
    holdout = []
    for i in sorted(set(indices)):
        if i < 0 or i + horizon > len(series) or i < split < i + horizon:
            continue
        outcome = float(
            np.prod(1 + series[i : i + horizon])
            - np.prod(1 + benchmark[i : i + horizon])
        )
        (samples if i + horizon <= split else holdout).append(outcome)
    result = {
        "count": len(samples),
        "holdout": len(holdout),
        "status": "insufficient_evidence",
    }
    if len(samples) >= 10:
        median = float(np.median(samples))
        result.update(
            status="descriptive_only",
            median=median,
            range_10_90=np.quantile(samples, [0.1, 0.9]).tolist(),
        )
        if holdout:
            result.update(
                mae=float(np.mean(np.abs(np.array(holdout) - median))),
                baseline_mae=float(np.mean(np.abs(holdout))),
            )
    return result


# Ordered, deterministic taxonomy. No inferred direction from a keyword.
import re
from functools import lru_cache

TOPICS = {
    "sanctions": r"sanctions?|embargo|sankcj\w*",
    "supply": r"supply chain|shortage|logistics|łańcuch\w* dostaw",
    "guidance": r"guidance|outlook|prognoz\w*",
    "mergers": r"merger|acquisition|takeover|buyout|przejęci\w*|fuzj\w*",
    "earnings": r"eps|earnings|quarterly results|profit|revenue|wynik\w* finansow\w*",
    "rates": r"(?:interest )?rates?|basis points|st[oó]p\w* procentow\w*",
    "inflation": r"inflation|cpi|pce|inflacj\w*",
    "gdp": r"gdp|pkb",
    "jobs": r"payrolls?|jobs|unemployment|bezroboci\w*",
    "regulation": r"regulation|regulator\w*|antitrust|regulacj\w*",
    "fiscal": r"taxes|tax|budget|fiscal|budżet\w*",
    "monetary": r"fed|fomc|ecb|monetary policy|polityk\w* pieniężn\w*",
    "liquidity": r"liquidity|płynnoś\w*",
    "geopolitics": r"war|conflict|invasion|wojn\w*|konflikt\w*",
    "commodities": r"crude|oil|gas|gold|copper|rop[aęy]|surowc\w*",
}
PATTERNS = [
    (name, re.compile(r"\b(?:" + pattern + r")\b", re.I))
    for name, pattern in TOPICS.items()
]


@lru_cache(maxsize=4096)
def classify(title):
    return next((name for name, regex in PATTERNS if regex.search(title)), "other")


def scenarios(category):
    if category in ("rates", "inflation", "monetary", "fiscal"):
        return [
            "Jeżeli koszt finansowania wzrośnie, presja na wyceny może się zwiększyć.",
            "Jeżeli rentowności spadną, presja może osłabnąć.",
        ]
    if category in ("earnings", "guidance"):
        return [
            "Wyniki powyżej oczekiwań mogą poprawić ocenę spółki.",
            "Słabsze marże mogą ograniczyć taką reakcję.",
        ]
    return [
        "Jeśli skutki utrzymają się, zmienność powiązanych pozycji może wzrosnąć.",
        "Jeśli rynek uwzględnił informację wcześniej, reakcja może być ograniczona.",
    ]


def cluster(items):
    """Same UTC day, topic and direct tickers; require overlapping lexical evidence."""
    groups = {}
    for item in items:
        tokens = frozenset(re.findall(r"\w{3,}", item["title"].casefold()))
        key = (
            item["published"][:10],
            item["category"],
            tuple(
                sorted(k for k, v in item["evidence"].items() if v["kind"] == "direct")
            ),
        )
        bucket = groups.setdefault(key, {})
        for prior, leader in bucket.items():
            if len(tokens & prior) >= 3 and len(tokens & prior) >= 0.6 * len(
                tokens | prior
            ):
                item["group"] = leader
                break
        else:
            item["group"] = item["id"]
            bucket[tokens] = item["id"]
    return items


def abnormal_returns(asset, benchmark, entries, horizon=5, window=120):
    """Single asset and benchmark. Entry is a common close, followed by h returns."""
    a, b = np.asarray(asset, dtype=float), np.asarray(benchmark, dtype=float)
    if (
        a.ndim != 1
        or a.shape != b.shape
        or horizon not in (1, 5, 10, 20, 60)
        or window < 60
    ):
        raise ValueError("Invalid event panel")
    accepted = []
    last = -1
    rejected = {"overlap": 0, "missing": 0, "flat": 0}
    for i in sorted(set(entries)):
        if i <= last:
            rejected["overlap"] += 1
            continue
        if i < window + 1 or i + horizon > len(a):
            rejected["missing"] += 1
            continue
        sample = slice(i - window - 1, i - 1)
        reaction = slice(i, i + horizon)
        x, y = b[sample], a[sample]
        values = np.r_[x, y, a[reaction], b[reaction]]
        if not np.isfinite(values).all() or np.min(values) <= -1:
            rejected["missing"] += 1
            continue
        centered = x - x.mean()
        if centered @ centered < 1e-14:
            rejected["flat"] += 1
            continue
        beta = float(centered @ (y - y.mean()) / (centered @ centered))
        alpha = float(y.mean() - beta * x.mean())
        ar = a[reaction] - alpha - beta * b[reaction]
        accepted.append(
            dict(
                index=i,
                beta=beta,
                alpha=alpha,
                ar=ar.tolist(),
                car=float(ar.sum()),
                market_adjusted=float((a[reaction] - b[reaction]).sum()),
            )
        )
        last = i + horizon - 1
    result = dict(
        method="ols-gap1-block-v1",
        horizon=horizon,
        window=window,
        count=len(accepted),
        rejected=rejected,
        status="insufficient_evidence",
    )
    if len(accepted) < 10:
        return result
    paths = np.asarray([r["ar"] for r in accepted])
    aar = paths.mean(axis=0)
    n = len(paths)
    rng = np.random.default_rng(42)
    # Circular blocks preserve short-range dependence among consecutive events.
    size = max(2, round(n ** (1 / 3)))
    starts = rng.integers(0, n, (2000, (n + size - 1) // size))
    indices = ((starts[:, :, None] + np.arange(size)) % n).reshape(2000, -1)[:, :n]
    samples = paths.sum(axis=1)[indices].mean(axis=1)
    result.update(
        status="descriptive_only",
        aar=aar.tolist(),
        caar=aar.cumsum().tolist(),
        interval=np.quantile(samples, [0.025, 0.975]).tolist(),
        block=size,
        events=accepted,
    )
    return result
