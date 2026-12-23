"""Point-in-time event studies for a single-user research sandbox."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

import store

router = APIRouter(prefix="/research-lab", tags=["Research Lab"])
MIN_SAMPLE = 10
ARCHIVE = "lab_events_v1"
LOG = "lab_predictions_v1"
Name = Annotated[str, Field(min_length=1, max_length=100)]
Horizon = Literal[1, 5, 10, 20, 60, "1h"]
Number = Annotated[float, Field(ge=-1e9, le=1e9)]
Return = Annotated[float, Field(ge=-1, le=1e4)]
Probability = Annotated[float, Field(ge=0, le=1)]


def now():
    return datetime.now(timezone.utc)


class Strict(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


class Target(Strict):
    category: Name
    asset: Name
    benchmark: Name
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")] = "PLN"
    horizon: Horizon = 5
    k: int = Field(default=20, ge=10, le=100)


class Event(Strict):
    event_id: Name
    title: str = Field(min_length=1, max_length=500)
    category: Name
    asset: Name
    benchmark: Name
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    horizon: Horizon
    published: AwareDatetime
    available: AwareDatetime
    source: str = Field(min_length=1, max_length=500)
    quality: Probability
    regime: Name | None = None
    expected: Number | None = None
    actual: Number | None = None
    rate: Number | None = None
    inflation: Number | None = None
    volatility: Annotated[float, Field(ge=0, le=1e6)] | None = None
    embedding: list[Number] | None = Field(default=None, min_length=1, max_length=1024)
    embedding_model: Name | None = None

    @model_validator(mode="after")
    def temporal(self):
        if (
            self.published > self.available
            or self.available > now()
            or self.asset == self.benchmark
        ):
            raise ValueError("Invalid point-in-time data")
        if (self.embedding is None) != (self.embedding_model is None):
            raise ValueError("Embedding and model must be supplied together")
        return self

    def group(self):
        return (self.category, self.asset, self.benchmark, self.currency, self.horizon)

    def uid(self):
        return hashlib.sha256(
            json.dumps([self.event_id, *self.group()]).encode()
        ).hexdigest()

    def features(self):
        surprise = (
            None
            if self.actual is None or self.expected is None
            else self.actual - self.expected
        )
        return (surprise, self.rate, self.inflation, self.volatility)


class Observation(Event):
    entry: AwareDatetime
    outcome: AwareDatetime
    asset_return: Return
    benchmark_return: Return
    mapped: list[Name] | None = Field(default=None, max_length=100)
    confirmed: list[Name] | None = Field(default=None, max_length=100)
    verified: Literal[True]
    path: list[Return] | None = Field(default=None, max_length=61)
    benchmark_path: list[Return] | None = Field(default=None, max_length=61)

    @model_validator(mode="after")
    def window(self):
        if (self.path is None) != (self.benchmark_path is None):
            raise ValueError("Both cumulative paths required")
        if self.path is not None:
            for path, last in (
                (self.path, self.asset_return),
                (self.benchmark_path, self.benchmark_return),
            ):
                if (
                    self.horizon == "1h"
                    or len(path) != 1 + self.horizon
                    or path[0] != 0
                    or abs(path[-1] - last) > 1e-9
                    or -1 in path[:-1]
                ):
                    raise ValueError("Inconsistent cumulative path")
        minimum = (
            timedelta(hours=1)
            if self.horizon == "1h"
            else timedelta(days=self.horizon - 1)
        )
        if (
            not self.available <= self.entry < self.outcome <= now()
            or self.outcome - self.entry < minimum
        ):
            raise ValueError("Inconsistent response window")
        return self

    @property
    def excess(self):
        return self.asset_return - self.benchmark_return


class Batch(Strict):
    rows: list[Observation] = Field(min_length=1, max_length=2000)


def load_events():
    return [Observation.model_validate(x) for x in store.records(ARCHIVE)]


def rank(rows, target):
    # All scales come from the already observable training partition.
    x = np.array([r.features() for r in rows], dtype=float)
    q = np.array(target.features(), dtype=float)
    scale = np.array(
        [np.std(v[np.isfinite(v)]) if np.isfinite(v).any() else 0 for v in x.T]
    )
    common = np.isfinite(x) & np.isfinite(q) & (scale > 1e-12)
    similarity = np.where(common, 1 / (1 + abs(x - q) / np.maximum(scale, 1e-12)), 0)
    numeric = similarity.sum(axis=1) / max(
        1, int((np.isfinite(q) & (scale > 1e-12)).sum())
    )
    words = set(target.title.casefold().split())

    def score(i):
        r = rows[i]
        terms = set(r.title.casefold().split())
        text = len(terms & words) / len(terms | words)
        if (
            target.embedding
            and r.embedding_model == target.embedding_model
            and len(r.embedding) == len(target.embedding)
        ):
            denom = np.linalg.norm(target.embedding) * np.linalg.norm(r.embedding)
            if denom > 0:
                text = float((1 + np.dot(target.embedding, r.embedding) / denom) / 2)
        return (
            0.4 * numeric[i]
            + 0.25 * text
            + 0.2 * (target.regime is not None and r.regime == target.regime)
            + 0.15 * r.quality
        )

    return sorted(
        range(len(rows)),
        key=lambda i: (score(i), rows[i].available, rows[i].event_id),
        reverse=True,
    )


def describe(rows):
    if len(rows) < MIN_SAMPLE:
        return {"status": "insufficient_evidence", "count": len(rows)}
    a = np.asarray([r.excess for r in rows])
    return {
        "status": "descriptive_only",
        "count": len(rows),
        "median": float(np.median(a)),
        "mean": float(a.mean()),
        "std": float(a.std(ddof=1)),
        "range_10_90": np.quantile(a, [0.1, 0.9]).tolist(),
        "iqr": np.quantile(a, [0.25, 0.75]).tolist(),
        "ids": [r.event_id for r in rows],
    }


def eligible(rows, target):
    return [
        r
        for r in rows
        if r.group() == target.group()
        and r.outcome < target.available
        and r.event_id != target.event_id
        and r.quality > 0
    ]


def historical_brief(category, assets, cutoff):
    """Public research observations grouped by like-for-like evaluation basis."""
    groups = {}
    for row in load_events():
        if row.category == category and row.asset in assets and row.outcome < cutoff and row.quality > 0:
            groups.setdefault(row.group(), []).append(row)
    ranked = sorted(groups, key=lambda group: (-len(groups[group]), str(group)))
    output = []
    for group in ranked[:2]:
        _, asset, benchmark, currency, horizon = group
        rows = sorted(groups[group], key=lambda row: row.published, reverse=True)
        examples = [row.model_dump(mode="json", include={"event_id", "title", "source", "published", "available",
                   "entry", "outcome", "asset_return", "benchmark_return", "expected", "actual", "quality"})
                    | {"benchmark_adjusted_return": row.excess} for row in rows[:3]]
        output.append(dict(asset=asset, benchmark=benchmark, currency=currency, horizon=horizon,
                           sample=describe(rows), observed_examples=examples))
    return dict(status="success" if output else "insufficient_evidence", category=category, cutoff=cutoff.isoformat(),
                groups=output, reason=None if output else "no_matched_verified_outcomes" if assets else "verified_asset_required",
                limitations="Observed associations; comparable benchmark and horizon required. No causal attribution or market surprise without point-in-time expectations.")


def match(rows, target, k=20):
    past = eligible(rows, target)
    if len(past) < MIN_SAMPLE:
        return describe(past)
    return describe([past[i] for i in rank(past, target)[:k]])


def for_news(
    title: str, category: str, asset: str, published: datetime, horizon: int = 5
):
    if not published.tzinfo or published > now():
        return describe([])
    past = [
        r
        for r in load_events()
        if (r.category, r.asset, r.horizon) == (category, asset, horizon)
        and r.outcome < published
        and r.quality > 0
    ]
    if not past:
        return describe([])
    from collections import Counter

    benchmark, currency = sorted(
        Counter((r.benchmark, r.currency) for r in past).items(),
        key=lambda z: (-z[1], z[0]),
    )[0][0]
    query = Event(
        event_id="incoming",
        title=title[:500],
        category=category,
        asset=asset,
        benchmark=benchmark,
        currency=currency,
        horizon=horizon,
        published=published,
        available=published,
        source="news",
        quality=1,
    )
    return dict(
        match(past, query), benchmark=benchmark, currency=currency, horizon=horizon
    )


def classification(tp, fp, fn):
    return dict(
        precision=tp / (tp + fp) if tp + fp else None,
        recall=tp / (tp + fn) if tp + fn else None,
        f1=2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
    )


def metrics(actual, predicted, intervals=None):
    if not actual:
        return {"count": 0}
    a = np.array(actual)
    p = np.array(predicted)
    err = a - p
    pos = a > 0
    predicted_positive = p > 0
    summary = dict(
        count=len(a),
        mae=float(np.mean(abs(err))),
        rmse=float(np.sqrt(np.mean(err**2))),
        bias=float(np.mean(err)),
        direction=float(np.mean(np.sign(a) == np.sign(p))),
        **classification(
            int(sum(pos & predicted_positive)),
            int(sum(~pos & predicted_positive)),
            int(sum(pos & ~predicted_positive)),
        ),
    )
    if intervals is not None:
        lower, upper = np.asarray(intervals).T
        summary["coverage"] = float(np.mean((lower <= a) & (a <= upper)))
    return summary


def evaluate(rows, k):
    if len(rows) > 2000:
        raise HTTPException(422, "Narrow the study to 2000 outcomes")
    ordered = sorted(rows, key=lambda r: (r.available, r.event_id))
    cut = int(0.7 * len(ordered))
    test = ordered[cut:]
    if not test:
        return {"status": "insufficient_evidence", "count": 0}
    fixed = [
        r for r in ordered[:cut] if r.outcome < test[0].available and r.quality > 0
    ]
    actual = []
    forecasts = []
    intervals = []
    regimes = {}
    trace = []
    sizes = sorted({10, k, 40})
    alternatives = {n: [] for n in sizes}
    for target in test:
        if not target.quality:
            continue
        training = eligible(ordered, target)
        if len(training) < MIN_SAMPLE:
            continue
        index = rank(training, target)
        for size in sizes:
            alternatives[size].append(
                float(np.median([training[i].excess for i in index[:size]]))
            )
        estimate = describe([training[i] for i in index[:k]])
        forecasts.append(estimate["median"])
        intervals.append(estimate["range_10_90"])
        # Record the as-of estimate before reading the test label.
        trace.append(
            {
                "event": target.event_id,
                "as_of": target.available,
                "last_label": max(x.outcome for x in training),
                "estimate": estimate["median"],
            }
        )
        regimes.setdefault(target.regime or "unknown", []).append(len(actual))
        actual.append(target.excess)
    if len(actual) < MIN_SAMPLE:
        return {
            "status": "insufficient_evidence",
            "count": len(actual),
            "test_size": len(test),
        }
    tp = fp = fn = annotated = 0
    for target in test:
        if target.mapped is None or target.confirmed is None:
            continue
        annotated += 1
        a, b = set(target.mapped), set(target.confirmed)
        tp += len(a & b)
        fp += len(a - b)
        fn += len(b - a)
    return {
        "status": "retrospective",
        "count": len(actual),
        "test_size": len(test),
        "walk": metrics(actual, forecasts, intervals),
        "zero": metrics(actual, [0] * len(actual)),
        "fixed": metrics(
            actual, [float(np.median([r.excess for r in fixed]))] * len(actual)
        )
        if len(fixed) >= MIN_SAMPLE
        else None,
        "sensitivity": {
            str(n): metrics(actual, v)["mae"] for n, v in alternatives.items()
        },
        "regimes": {
            name: metrics([actual[i] for i in ids], [forecasts[i] for i in ids])
            if len(ids) >= MIN_SAMPLE
            else {"count": len(ids)}
            for name, ids in regimes.items()
        },
        "mapping": dict(count=annotated, **classification(tp, fp, fn))
        if annotated >= MIN_SAMPLE
        else None,
        "trace": trace,
        "trace_actual": actual,
    }


def synthetic(horizon):
    rng = np.random.default_rng(591)
    rows = []
    for i in range(120):
        start = datetime(2010, 1, 1, tzinfo=timezone.utc) + timedelta(days=i * 40)
        duration = timedelta(hours=1) if horizon == "1h" else timedelta(days=horizon)
        regime = "stress" if i % 3 == 0 else "normal"
        s, b, eps = rng.standard_normal(3)
        rows.append(
            Observation(
                event_id=str(i),
                title="Example quarterly update",
                category="earnings",
                asset="NVDA",
                benchmark="SPY",
                currency="PLN",
                published=start,
                available=start,
                entry=start,
                outcome=start + duration,
                horizon=horizon,
                actual=s,
                expected=0,
                regime=regime,
                volatility=0.3 if regime == "stress" else 0.15,
                asset_return=0.01 * b
                + 0.005 * s
                + 0.01 * eps * np.sqrt(duration.total_seconds() / 86400),
                benchmark_return=0.01 * b,
                source="synthetic",
                quality=1,
                verified=True,
                confirmed=["NVDA"],
                mapped=["NVDA"] if i % 5 else ["SPY"],
            )
        )
    return rows


@router.post("/demo")
def demo(req: Target):
    return {
        "source": "synthetic",
        "asset": "NVDA",
        "benchmark": "SPY",
        **evaluate(synthetic(req.horizon), req.k),
    }


@router.post("/import")
def ingest(batch: Batch):
    indexed = {row.uid(): row.model_dump(mode="json") for row in batch.rows}
    if len(indexed) != len(batch.rows):
        raise HTTPException(422, "Duplicate event identifiers")
    store.archive(ARCHIVE, indexed)
    return {"stored": len(indexed)}


class OutcomeReview(Strict):
    observation_id: str = Field(pattern=r"^[a-f0-9]{64}:(?:1|5|10|20|60)$")
    decision: Literal["approve", "reject"]
    confirmed_by_operator: Literal[True]
    evidence_url: str = Field(min_length=8,max_length=500)
    note: str = Field(min_length=20,max_length=1000)


REVIEW_ARCHIVE="news_outcome_reviews_v1"


@router.get("/observed")
def observed_candidates(limit: int=Query(default=100,ge=1,le=500)):
    """Only public events and measured outcomes; no access to private books."""
    import observed
    rows=store.records(observed.DONE, limit=limit)
    ids=[r["uid"]+":"+str(r["horizon"]) for r in rows]
    reviews=store.batch(REVIEW_ARCHIVE,ids)
    return {"items":[dict(row, observation_id=uid, review=reviews.get(uid))
                     for uid,row in zip(ids,rows)]}


@router.post("/observed/review")
def review_outcome(req: OutcomeReview):
    """Explicit owner/operator review, never a model tool. Verify measured
    paths, preserve original event/analysis and create a separate receipt."""
    import math
    from urllib.parse import urlsplit
    import news_events
    import observed
    try:
        url=urlsplit(req.evidence_url)
        if url.scheme!="https" or not url.hostname or url.username or url.password:
            raise ValueError()
    except ValueError:
        raise HTTPException(422,"Use an HTTPS evidence URL")
    request=req.model_dump(mode="json")
    with store.database(serialized=True) as sql:
        row=news_events.read(sql,observed.DONE,req.observation_id)
        if not row:
            raise HTTPException(404,"Unknown observed outcome")
        prior=news_events.read(sql,REVIEW_ARCHIVE,req.observation_id)
        if prior:
            if prior["request"]==request:
                return prior
            raise HTTPException(409,"Outcome already reviewed; prior receipt preserved")
        receipt=dict(request=request,reviewed_at=now().isoformat(),status="rejected",
                     outcome_id=req.observation_id, event_revision=row.get("event_revision"),
                     price_receipt_hash=row.get("price_receipt_hash"), observation=None)
        if req.decision=="approve":
            evidence=row.get("price_receipt")
            event=news_events.read(sql,news_events.REVISIONS,row.get("event_revision") or "")
            if not row.get("review_eligible") or not evidence or not event or event["id"]!=row["event"]:
                raise HTTPException(422,"Missing point-in-time price or event provenance")
            if news_events.digest(evidence)!=row["price_receipt_hash"]:
                raise HTTPException(422,"Price receipt mismatch")
            try:
                from live_features import number
                if datetime.fromisoformat(event["acquired"]) > datetime.fromisoformat(row["seen"]) or event["published"] != row["published"]:
                    raise ValueError()
                h=row["horizon"]
                a,b=(evidence["closes"][k] for k in ("asset","benchmark"))
                dates=[x["date"] for x in a]
                if (len(a)!=h+1 or len(b)!=h+1 or dates!=[x["date"] for x in b]
                    or dates!=sorted(set(dates)) or dates[0]!=row["start"] or dates[-1]!=row["end"]):
                    raise ValueError()
                paths=[[number(x["price"])/number(seq[0]["price"])-1 for x in seq] for seq in (a,b)]
                if not all(math.isclose(path[-1],row[key],rel_tol=0,abs_tol=1e-12)
                           for path,key in zip(paths,("asset_return","benchmark_return"))):
                    raise ValueError()
                benchmark={"SPY.US":"SPY","bitcoin":"BTC"}[row["benchmark"]]
                if benchmark==row["asset"]:
                    raise ValueError()
                # Daily closes have date granularity, not actual execution
                # timestamps. Use end-of-day UTC as conservative availability.
                entry=datetime.fromisoformat(dates[0]+"T23:59:59+00:00")
                outcome=datetime.fromisoformat(dates[-1]+"T23:59:59+00:00")
                for source in evidence["series"].values():
                    retrieved=datetime.fromisoformat(source["retrieved"])
                    if not outcome <= retrieved <= datetime.fromisoformat(row["closed"]):
                        raise ValueError()
                obs=Observation(event_id=row["event"],title=event["title"],category=row["category"],
                    asset=row["asset"],benchmark=benchmark,currency="USD",horizon=h,
                    published=datetime.fromisoformat(row["published"]),available=datetime.fromisoformat(row["seen"]),
                    entry=entry,outcome=outcome,asset_return=paths[0][-1],benchmark_return=paths[1][-1],
                    path=paths[0],benchmark_path=paths[1],verified=True,quality=1,
                    source=("Operator-confirmed observed closes: "+req.evidence_url)[:500])
            except (ValueError,TypeError,KeyError,ArithmeticError):
                raise HTTPException(422,"Invalid or nonreproducible observed prices")
            if news_events.read(sql,ARCHIVE,obs.uid()):
                raise HTTPException(409,"Research observation already exists")
            store.archive_in(sql,ARCHIVE,{obs.uid():obs.model_dump(mode="json")})
            receipt.update(status="approved_observed_returns",observation=obs.uid(),
                           limitation="operator confirmed observed prices, not causal economic hypothesis")
        store.archive_in(sql,REVIEW_ARCHIVE,{req.observation_id:receipt})
    # Refresh the existing verified findings engine, never promote model
    # claims. Insufficient sample stays uncompiled (existing min sample).
    if req.decision=="approve":
        try:
            import findings
            findings.compile_rows(load_events())
        except Exception:
            import logging
            logging.getLogger(__name__).warning("Verified findings refresh pending")
    return receipt


@router.post("/report")
def report(req: Target):
    group = (req.category, req.asset, req.benchmark, req.currency, req.horizon)
    return {
        "source": "import",
        **evaluate([r for r in load_events() if r.group() == group], req.k),
    }


@router.post("/match")
def search(req: Event):
    return match(load_events(), req)


@router.post("/record")
def record(req: Event):
    stamp = now()
    events = load_events()
    if any(r.uid() == req.uid() for r in events):
        raise HTTPException(409, "Outcome already present")
    estimate = match(events, req)
    item = {
        "recorded": stamp.isoformat(),
        "event": req.model_dump(mode="json"),
        "estimate": estimate,
    }
    with store.database() as sql:
        if not sql(
            "INSERT INTO archive(kind,uid,payload,updated) VALUES (?,?,?,?) ON CONFLICT(kind,uid) DO NOTHING RETURNING uid",
            (LOG, req.uid(), json.dumps(item), stamp.isoformat()),
        ).fetchone():
            raise HTTPException(409, "Already recorded")
    return item


@router.get("/records")
def records():
    return store.records(LOG)


@router.post("/prospective")
def prospective(req: Target):
    """Only score snapshots created before the first measurement."""
    group = (req.category, req.asset, req.benchmark, req.currency, req.horizon)
    realized = {
        r.uid(): r for r in load_events() if r.group() == group and r.quality > 0
    }
    actual = []
    predicted = []
    intervals = []
    for item in store.records(LOG):
        query = Event.model_validate(item["event"])
        label = realized.get(query.uid())
        estimate = item["estimate"]
        if (
            not label
            or "median" not in estimate
            or datetime.fromisoformat(item["recorded"]) >= label.entry
        ):
            continue
        if any(
            getattr(query, key) != getattr(label, key) for key in Event.model_fields
        ):
            continue
        actual.append(label.excess)
        predicted.append(estimate["median"])
        intervals.append(estimate["range_10_90"])
    if len(actual) < MIN_SAMPLE:
        return {"status": "insufficient_evidence", "count": len(actual)}
    return {
        "status": "prospective",
        "count": len(actual),
        "walk": metrics(actual, predicted, intervals),
        "zero": metrics(actual, [0] * len(actual)),
    }


class CsvPayload(Strict):
    content: str = Field(max_length=10000000)


@router.post("/csv")
def ingest_csv(data: CsvPayload):
    import csv
    import io

    try:
        table = csv.DictReader(
            io.StringIO(data.content.lstrip("\ufeff"), newline=""), strict=True
        )
        if (
            not table.fieldnames
            or len(set(table.fieldnames)) != len(table.fieldnames)
            or not set(table.fieldnames) <= Observation.model_fields.keys()
        ):
            raise ValueError("Check CSV headers")
        rows = []
        for row in table:
            if len(rows) >= 2000 or None in row:
                raise ValueError("CSV size")
            values = {k: v.strip() for k, v in row.items() if v and v.strip()}
            for name in ("embedding", "mapped", "confirmed"):
                if name in values:
                    values[name] = json.loads(values[name])
            if values["horizon"] != "1h":
                values["horizon"] = int(values["horizon"])
            values["verified"] = values["verified"].lower() == "true"
            rows.append(Observation.model_validate(values))
        return ingest(Batch(rows=rows))
    except (csv.Error, ValueError, KeyError, RecursionError):
        raise HTTPException(422, "Invalid event CSV")


def reactions(rows):
    """Only observed cumulative returns. Never infer a trajectory from endpoints."""
    result = describe(rows)
    if len(rows) < MIN_SAMPLE:
        return result
    for name, x in (
        ("asset", np.array([r.asset_return for r in rows])),
        ("excess", np.array([r.excess for r in rows])),
    ):
        result[name] = dict(
            mean=float(x.mean()),
            median=float(np.median(x)),
            sd=float(x.std(ddof=1)),
            positive=float(np.mean(x > 0)),
            negative=float(np.mean(x < 0)),
            p10_p90=np.quantile(x, [0.1, 0.9]).tolist(),
        )
    complete = [r for r in rows if r.path]
    result["path_count"] = len(complete)
    if len(complete) < MIN_SAMPLE:
        return result
    a = np.asarray([r.path for r in complete])
    b = np.asarray([r.benchmark_path for r in complete])
    for key, x in (("asset_path", a), ("excess_path", a - b)):
        result[key] = dict(
            mean=x.mean(axis=0).tolist(),
            median=np.median(x, axis=0).tolist(),
            band_10_90=np.quantile(x, [0.1, 0.9], axis=0).tolist(),
        )
    dd = (1 + a) / np.maximum.accumulate(1 + a, axis=1) - 1

    def recovery(path):
        loss = np.flatnonzero(path < 0)
        if not len(loss):
            return 0
        rec = np.flatnonzero(path[loss[0] :] >= 0)
        return int(loss[0] + rec[0]) if len(rec) else None

    result["paths"] = [
        dict(
            id=r.event_id,
            values=r.path,
            max_drawdown=float(d.min()),
            recovery_session=recovery(x),
        )
        for r, x, d in zip(complete, a, dd)
    ]
    return result


@router.post("/reactions")
def reaction_report(req: Target):
    group = (req.category, req.asset, req.benchmark, req.currency, req.horizon)
    rows = sorted(
        (r for r in load_events() if r.group() == group and r.quality > 0),
        key=lambda r: r.outcome,
        reverse=True,
    )[: req.k]
    return dict(reactions(rows), unit="fraction", group=group)


class Trial(Target):
    hypothesis: str = Field(min_length=8, max_length=500)


@router.post("/experiments")
def experiment(req: Trial):
    group = (req.category, req.asset, req.benchmark, req.currency, req.horizon)
    rows = sorted(
        [r for r in load_events() if r.group() == group and r.quality > 0],
        key=lambda r: r.available,
    )
    n = len(rows)
    if n < 50:
        return dict(status="insufficient_evidence", count=n)
    if n > 2000:
        raise HTTPException(422, "Narrow the study")
    a, b = int(0.6 * n), int(0.8 * n)
    train = [r for r in rows[:a] if r.outcome < rows[a].available]
    val = [r for r in rows[a:b] if r.outcome < rows[b].available]
    test = rows[b:]
    if min(map(len, (train, val, test))) < MIN_SAMPLE:
        return dict(status="insufficient_evidence", count=n)

    def score(fit, holdout):
        truth = np.asarray([r.excess for r in holdout])
        pred = np.asarray([match(fit, r, req.k)["median"] for r in holdout])
        return dict(
            mae=float(np.abs(pred - truth).mean()),
            zero_mae=float(np.abs(truth).mean()),
            median_mae=float(np.abs(np.median([r.excess for r in fit]) - truth).mean()),
            start=holdout[0].available.isoformat(),
            end=holdout[-1].outcome.isoformat(),
            n=len(holdout),
        )

    key = hashlib.sha256(
        json.dumps([r.model_dump(mode="json") for r in rows], sort_keys=True).encode()
    ).hexdigest()
    result = dict(
        status="retrospective",
        dataset=key,
        method="historical_neighbors_v1",
        parameters=req.model_dump(),
        train_n=len(train),
        validation=score(train, val),
        test=score(train + val, test),
        recorded=now().isoformat(),
        limits=[
            "Repeated tests are not independent",
            "No trading costs or survivorship correction",
        ],
    )
    uid = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
    store.archive("experiments_v1", {uid: dict(result, id=uid)})
    return dict(result, id=uid)


@router.get("/experiments")
def trials():
    return store.records("experiments_v1", limit=100)
