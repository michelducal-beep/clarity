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
    "rates": r"(?:interest )?rates?|basis points|borrowing costs?|policy rate|st[oó]p\w* procentow\w*",
    "inflation": r"inflation|cpi|pce|inflacj\w*",
    "gdp": r"gdp|pkb",
    "jobs": r"payrolls?|jobs|employment|unemployment|bezroboci\w*",
    "regulation": r"regulation|regulator\w*|antitrust|regulacj\w*",
    "fiscal": r"taxes|tax|budget|fiscal|budżet\w*",
    "monetary": r"fed|fomc|ecb|monetary policy|polityk\w* pieniężn\w*",
    "liquidity": r"liquidity|płynnoś\w*",
    "geopolitics": r"war|conflict|invasion|wojn\w*|konflikt\w*",
    "commodities": r"crude|oil|gas|gold|copper|rop[aęy]|surowc\w*",
    "trade": r"tariffs?|trade policy|export controls?|export ban|import dut(?:y|ies)|banned.{1,24}(?:chips|gpus)|cł[oa]|kontrol\w* eksport\w*",
    "technology": r"semiconductors?|artificial intelligence|chipmakers?|cybersecurity|półprzewodnik\w*",
    "credit": r"credit spreads?|default risk|credit downgrade|bankruptcy|niewypłacalnoś\w*",
    "valuation": r"valuation|price.to.earnings|wycen\w*",
    "stability": r"financial stability|bank run|systemic risk|stabilnoś\w* finansow\w*",
    "crypto_adoption": r"institutional adoption|spot bitcoin etf|digital asset custody",
    "recession": r"recession|economic contraction|recesj\w*",
    "legal": r"lawsuit|litigation|court ruling|pozew|wyrok",
    "disaster": r"earthquake|hurricane|flood|natural disaster|powódź|trzęsienie ziemi",
    "crypto": r"crypto(?:currency)?|bitcoin|stablecoin|kryptowalut\w*",
    "innovation": r"innovation|new technology|clinical trial|innowacj\w*",
    "structural": r"structural change|demographic transition|transformacja",
    "sector_crisis": r"sector crisis|industry crisis|kryzys sektorow\w*",
    "sentiment": r"investor sentiment|risk appetite|market sentiment|nastroj\w* rynkow\w*",
}
PATTERNS = [
    (name, re.compile(r"\b(?:" + pattern + r")\b", re.I))
    for name, pattern in TOPICS.items()
]


@lru_cache(maxsize=4096)
def classify(title):
    return next((name for name, regex in PATTERNS if regex.search(title)), "other")


def categories(text):
    labels = [name for name, regex in PATTERNS if regex.search(text)]
    if "regulation" in labels and re.search(r"\b(?:crypto(?:currency)?|bitcoin|BTC|stablecoin)\b", text, re.I):
        labels.append("crypto_regulation")
    return labels or ["other"]


def named_issuer_in_title(name, text):
    """Conservative issuer-name evidence; ordinary-language names need
    context. Explicit venue-qualified tickers remain separately resolved."""
    if len(name) < 5 or not re.search(r"(?<!\w)"+re.escape(name)+r"(?!\w)", text, re.I):
        return False
    if name.casefold() == "apple":
        # Agricultural/food uses are not evidence of Apple Inc. Marketaux
        # explicit instrument tags are handled separately, not by this rule.
        if re.search(r"\b(?:orchards?|harvests?|crops?|fruit|cider|juice|growers?|pomology|produce|pie|sauce|apples)\b",text,re.I) and not re.search(r"\b(?:AAPL|Apple Inc|iPhone|iPad|MacBook|App Store)\b",text,re.I):
            return False
    return True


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


def market_model_reaction(asset, benchmark, event_index, horizon, window=120):
    """Individual conditional market-model residual; one return gap before
    event window, no causal or statistical-significance claim."""
    a,b=np.asarray(asset,dtype=float),np.asarray(benchmark,dtype=float)
    i=event_index
    if a.ndim != 1 or a.shape != b.shape or horizon not in (1,5,10,20,60) or window < 60 or i < window+1 or i+horizon>len(a):
        return {"status":"insufficient_evidence","reason":"missing"}
    x,y=b[i-window-1:i-1],a[i-window-1:i-1]
    reaction_a,reaction_b=a[i:i+horizon],b[i:i+horizon]
    values=np.r_[x,y,reaction_a,reaction_b]
    if not np.isfinite(values).all() or np.min(values)<=-1:
        return {"status":"insufficient_evidence","reason":"missing"}
    centered=x-x.mean()
    if centered@centered < 1e-14:
        return {"status":"insufficient_evidence","reason":"flat"}
    beta=float(centered@(y-y.mean())/(centered@centered))
    alpha=float(y.mean()-beta*x.mean())
    ar=reaction_a-alpha-beta*reaction_b
    return dict(status="descriptive_only",method="ols-gap1-block-v1",window=window,horizon=horizon,
                beta=beta,alpha=alpha,ar=ar.tolist(),car=float(ar.sum()),
                market_adjusted=float((reaction_a-reaction_b).sum()))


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
        row=market_model_reaction(a,b,i,horizon,window)
        if row["status"]!="descriptive_only":
            rejected[row["reason"]]+=1
            continue
        accepted.append(dict(index=i,**{k:row[k] for k in ("beta","alpha","ar","car","market_adjusted")}))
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
