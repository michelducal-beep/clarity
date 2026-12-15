"""Private, single-worker, resumable knowledge builds."""

import asyncio, hashlib, json, math, os, re, statistics
from datetime import datetime, UTC, timedelta
from typing import Literal
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, StrictBool
import numpy as np
import findings
import live_features as lf
import live_market as market
import live_profiles, live_context, observed, research_lab, store, transport, usage, regimes, actions

router = APIRouter(prefix="/live/factory")
RUN = "factory_run_v1"
CARDS = "asset_card_v1"
VERSIONS = "asset_card_history_v1"
LOCK = asyncio.Lock()


def now():
    return datetime.now(UTC)


class Scope(BaseModel, extra="forbid"):
    assets: list[str] = Field(default_factory=list, max_length=500)
    limit: int = Field(default=10, ge=1, le=500)
    budget: int = Field(default=0, ge=0, le=5000)
    years: int = Field(default=1, ge=1, le=15)
    news: StrictBool = False
    macro: StrictBool = False
    events: StrictBool = False
    seed: StrictBool = False
    cycles: int = Field(default=1, ge=1, le=90)
    interval_hours: int = Field(default=24, ge=24, le=720)


class Approval(Scope):
    digest: str
    approved: StrictBool


def seedlist():
    return [
        ("sec", v) for v in os.getenv("CLARITY_EQUITIES", EQUITIES).split()[:100]
    ] + [("crypto", v) for v in os.getenv("CLARITY_COINS", COINS).split()[:30]]


EQUITIES = "AAPL MSFT NVDA AMZN GOOGL META TSLA AVGO ORCL AMD INTC QCOM TXN ADI MU CRM ADBE NOW IBM CSCO AMAT LRCX KLAC PANW CRWD PLTR NFLX DIS CMCSA T VZ TMUS JPM BAC WFC C GS MS BLK AXP V MA SCHW CB PGR SPGI ICE CME MCO COF USB JNJ LLY PFE MRK ABBV TMO ABT ISRG AMGN GILD UNH CVS MDT BMY DHR WMT COST HD LOW TGT NKE MCD SBUX KO PEP PG CL KMB MDLZ PM XOM CVX COP SLB EOG CAT DE GE HON UPS FDX UNP RTX LMT BA NEE SO PLD AMT"
COINS = "bitcoin ethereum solana ripple cardano avalanche-2 polkadot chainlink litecoin bitcoin-cash dogecoin monero stellar tron cosmos near uniswap aave maker algorand filecoin tezos aptos sui arbitrum optimism injective-protocol render-token the-graph ethereum-classic"


@router.post("/plan")
def plan(scope: Scope):
    registry = market.registry()
    ids = (
        list(dict.fromkeys(scope.assets))
        if scope.assets
        else ([] if scope.seed else sorted(registry)[: scope.limit])
    )
    if len(ids) > scope.limit or any(i not in registry for i in ids):
        raise HTTPException(422, "Unknown or excessive scope")
    jobs = [["asset", i] for i in ids]
    if scope.seed:
        jobs.extend([list(x) for x in seedlist()[: max(0, scope.limit - len(ids))]])
    if scope.macro:
        jobs.append(["macro", "FRED"])
    if scope.news:
        jobs.append(["news", "Marketaux"])
    jobs.append(["settle", "local"])
    scope = scope.model_dump(exclude={"digest", "approved"})
    fingerprint = [scope, jobs, [(k, registry[k].get("providers")) for k in ids]]
    digest = hashlib.sha256(
        json.dumps(fingerprint, sort_keys=True).encode()
    ).hexdigest()
    count = len(jobs) - 1 - int(scope["news"]) - int(scope["macro"])
    estimate = (
        count * (2 + 3 * int(scope["events"]))
        + sum(k in ("crypto", "sec") for k, _ in jobs)
        + len(regimes.SERIES) * int(scope["macro"])
        + int(scope["news"])
    )
    return dict(
        scope=scope,
        jobs=jobs,
        digest=digest,
        estimated_requests=estimate * scope["cycles"],
        limits=usage.overview(["SEC", "CoinGecko", "EODHD", "Marketaux", "FRED"]),
    )


def state():
    return store.get_record(RUN, "main") or {}


def save(row):
    store.archive(RUN, {"main": row})


@router.post("/start")
def start(req: Approval):
    proposal = plan(req)
    if not req.approved or proposal["digest"] != req.digest:
        raise HTTPException(409, "Plan changed")
    with store.database() as sql:
        if os.getenv("DATABASE_URL"):
            sql("SELECT pg_advisory_xact_lock(hashtext(?))", (RUN,))
        else:
            sql("UPDATE archive SET updated=updated WHERE 0")
        prior = sql(
            "SELECT payload FROM archive WHERE kind=? AND uid=?", (RUN, "main")
        ).fetchone()
        if prior and json.loads(prior[0])["status"] != "done":
            raise HTTPException(409, "Existing build")
        row = dict(
            proposal,
            status="running",
            cycle=1,
            cursor=0,
            spent=0,
            attempt=0,
            started=now().isoformat(),
            errors=[],
            completed=0,
        )
        store.archive_in(sql, RUN, {"main": row})
    return row


def charge():
    row = state()
    if row["status"] != "running" or row["spent"] >= row["scope"]["budget"]:
        raise transport.IntegrationUnavailable("Factory cap")
    row["spent"] += 1
    save(row)


@router.post("/control/{command}")
async def control(command: Literal["pause", "resume", "cancel"]):
    async with LOCK:
        row = state()
        if not row or row["status"] == "done":
            raise HTTPException(409, "No build")
        row["status"] = {"pause": "paused", "resume": "running", "cancel": "done"}[
            command
        ]
        if command == "resume" and row.get("due"):
            row["status"] = "waiting"
        if command == "cancel":
            row["cancelled"] = True
        save(row)
        return row


def features(record):
    bars = record["bars"]
    days = sorted(bars)
    prices = np.array([lf.number(bars[d]["price"]) for d in days])
    if len(days) < 2 or days[-1] >= str(now().date()):
        raise ValueError()
    r = prices[1:] / prices[:-1] - 1
    gaps = [
        (datetime.fromisoformat(b) - datetime.fromisoformat(a)).days
        for a, b in zip(days, days[1:])
    ]
    issues = []
    if max(gaps) > 10:
        issues.append("gaps")
    if len(r) < 81:
        issues.append("short")
    if (now().date() - datetime.fromisoformat(days[-1]).date()).days > (
        2 if record["source"] == "CoinGecko" else 5
    ):
        issues.append("stale")
    emotion = lf.emotion(r)
    fear = (
        lf.fear(r[:, None], np.array([1.0]), emotion)
        if len(r) >= 81 and not issues
        else None
    )
    return dict(
        start=days[0],
        end=days[-1],
        count=len(days),
        issues=issues,
        large_moves=int(sum(abs(r) > 0.3)),
        annual_volatility=float(
            r.std(ddof=1) * math.sqrt(365 if record["source"] == "CoinGecko" else 252)
        )
        if len(r) >= 30
        else None,
        drawdown=min(emotion["drawdown"]),
        fear=fear,
        source=record["source"],
        symbol=record["symbol"],
        retrieved=record["retrieved"],
    )


async def build(kind, key, scope):
    if kind == "settle":
        await asyncio.to_thread(validate)
        await asyncio.to_thread(observed.settle)
        return "success"
    if kind == "news":
        return (await live_context.headlines({}, market.registry()))["status"]
    if kind == "macro":
        return (await regimes.refresh())["status"]
    if kind == "asset":
        asset = market.registry()[key]
    else:
        results = await market.discover(key, kind)
        candidates = [
            x
            for x in results
            if (x["ticker"] if kind == "sec" else x["providers"].get("coingecko"))
            == key
        ]
        if len(candidates) != 1:
            return "ambiguous_or_missing"
        asset = candidates[0]
    key = asset["id"]
    profile = store.get_record("live_profiles", key)
    if scope["budget"] and (
        not profile
        or datetime.fromisoformat(profile["retrieved_at"]) < now() - timedelta(days=7)
    ):
        profile = await live_profiles.profile(asset)
    card = dict(
        asset=key,
        ticker=asset["ticker"],
        name=asset["name"],
        kind=asset["kind"],
        profile=profile,
        prices=None,
        version="card-1",
    )
    try:
        source, symbol = lf.mapping(asset)
        span = 365 if source == "CoinGecko" else 365 * scope["years"]
        uid = f"{lf.VERSION}:{source}:{symbol}" + (f":{span}" if span != 365 else "")
        record = store.get_record("live_bars", uid)
        if scope["budget"] and (not record or record["checked"] != str(now().date())):
            record, _ = await lf.history(source, symbol, now().date(), span)
        if record:
            card["prices"] = await asyncio.to_thread(features, record)
        if scope["events"] and scope["budget"] and source == "EODHD":
            card["events"] = (await actions.refresh(key, asset))["status"]
    except (ValueError, TypeError, KeyError, transport.IntegrationUnavailable):
        card["price_error"] = "unavailable"
    card["status"] = (
        "success"
        if card["prices"]
        and not card["prices"]["issues"]
        and profile
        and profile["status"] == "success"
        and card.get("events", "success") == "success"
        else "partial"
    )
    digest = hashlib.sha256(json.dumps(card, sort_keys=True).encode()).hexdigest()
    prior = store.get_record(CARDS, key)
    if not prior or prior["digest"] != digest:
        card.update(digest=digest, available=now().isoformat())
        with store.database() as sql:
            store.archive_in(sql, CARDS, {key: card})
            store.archive_in(sql, VERSIONS, {digest + ":" + card["available"]: card})
    return card["status"]


async def step():
    async with LOCK:
        row = state()
        if row.get("status") == "waiting" and now() >= datetime.fromisoformat(
            row["due"]
        ):
            row["status"] = "running"
        if row.get("status") != "running":
            return False
        if row.get("due"):
            if now() < datetime.fromisoformat(row["due"]):
                return False
            row.pop("due")
            row.update(cursor=0, completed=0, errors=[], cycle=row["cycle"] + 1)
        kind, key = row["jobs"][row["cursor"]]
        row["attempt"] += 1
        save(row)
        token = transport.factory_charge.set(charge)
        try:
            result = await build(kind, key, row["scope"])
        except Exception:
            result = "failed"
        finally:
            transport.factory_charge.reset(token)
        row = state()
        if result == "failed" and row["attempt"] < 3:
            return True
        if result != "success":
            row["errors"] = (row["errors"] + [dict(job=key, status=result)])[-30:]
        else:
            row["completed"] += 1
        row["cursor"] += 1
        row["attempt"] = 0
        if row["cursor"] == len(row["jobs"]):
            if row.get("cycle", 1) < row["scope"].get("cycles", 1) and (
                not row["scope"]["budget"] or row["spent"] < row["scope"]["budget"]
            ):
                row.update(
                    status="waiting",
                    due=(
                        now() + timedelta(hours=row["scope"]["interval_hours"])
                    ).isoformat(),
                )
            else:
                row.update(status="done", finished=now().isoformat())
        save(row)
        return True


async def worker():
    while True:
        await asyncio.sleep(2)
        try:
            await step()
        except Exception:
            import logging

            logging.getLogger(__name__).warning("Factory worker unavailable")
            await asyncio.sleep(30)


@router.get("/status")
def status():
    with store.database() as sql:
        counts = dict(sql("SELECT kind,count(*) FROM archive GROUP BY kind").fetchall())
    cards = store.records(CARDS)
    prices = [c["prices"] for c in cards if c["prices"]]
    return dict(
        run=state(),
        catalog=len(market.registry()),
        models=counts.get(MODELS, 0),
        predictions=counts.get(research_lab.LOG, 0),
        cards=len(cards),
        complete=sum(c["status"] == "success" for c in cards),
        observations=sum(x["count"] for x in prices),
        fear=sum(bool(x["fear"]) for x in prices),
        events=counts.get(live_context.ARCHIVE, 0),
        verified=counts.get(research_lab.ARCHIVE, 0),
        reactions=counts.get(observed.DONE, 0),
        versions=counts.get(VERSIONS, 0),
        macro=counts.get("macro_v1", 0),
    )


@router.get("/cards")
def search(q: str = Query(min_length=1, max_length=100), at: datetime | None = None):
    if at and (not at.tzinfo or at > now()):
        raise HTTPException(422, "Invalid cutoff")
    hits = {}
    for card in store.records(VERSIONS if at else CARDS):
        if at and datetime.fromisoformat(card["available"]) > at:
            continue
        if (
            card["asset"] not in hits
            or hits[card["asset"]]["available"] < card["available"]
        ):
            hits[card["asset"]] = card
    return sorted(
        (
            card
            for card in hits.values()
            if q.casefold()
            in " ".join(card[k] for k in ("asset", "name", "ticker")).casefold()
        ),
        key=lambda x: (x["ticker"].casefold() != q.casefold(), x["asset"]),
    )[:20]


MODELS = "factory_models_v1"


def drift(trial):
    a = trial["validation"]["mae"]
    b = trial["test"]["mae"]
    return dict(
        validation_mae=a,
        test_mae=b,
        relative_change=b / a - 1 if a > 0 else None,
        review=b > 1.25 * a,
        beats_baselines=b < min(trial["test"]["zero_mae"], trial["test"]["median_mae"]),
    )


@router.post("/validate")
def validate():
    from collections import defaultdict

    groups = defaultdict(list)
    events = research_lab.load_events()
    findings.compile_rows(events)
    for event in events:
        if event.quality > 0:
            groups[event.group()].append(event)
    results = []
    for group, rows in sorted(groups.items(), key=lambda g: -len(g[1]))[:20]:
        category, asset, benchmark, currency, horizon = group
        params = dict(
            category=category,
            asset=asset,
            benchmark=benchmark,
            currency=currency,
            horizon=horizon,
        )
        digest = hashlib.sha256(
            json.dumps(
                sorted(
                    [r.model_dump(mode="json") for r in rows],
                    key=lambda r: r["event_id"],
                ),
                sort_keys=True,
            ).encode()
        ).hexdigest()
        uid = "neighbors_v1:" + digest
        cached = store.get_record(MODELS, uid)
        if cached:
            results.append(cached)
            continue
        model = dict(
            **params,
            version="historical_neighbors_v1",
            dataset=digest,
            count=len(rows),
            status="insufficient_evidence",
            recorded=now().isoformat(),
        )
        if len(rows) > 2000:
            model["status"] = "narrow_scope"
        elif len(rows) >= 50:
            trial = research_lab.experiment(
                research_lab.Trial(
                    **params,
                    hypothesis="Median neighbors beat zero and historical median MAE",
                )
            )
            if trial.get("status") == "retrospective":
                model.update(
                    status="research_only",
                    experiment=trial["id"],
                    diagnostic=drift(trial),
                )
        store.archive(MODELS, {uid: model})
        results.append(model)
    return dict(models=results, groups=len(groups))


def context(keys, cutoff):
    found = {}
    if not keys:
        return found
    for card in store.records(VERSIONS):
        key = card["asset"]
        if key not in keys or datetime.fromisoformat(card["available"]) > cutoff:
            continue
        if key not in found or card["available"] > found[key]["available"]:
            found[key] = {
                k: card[k]
                for k in ("digest", "available", "prices", "version", "status")
            }
    return found


@router.get("/study")
def study(
    asset: str = Query(min_length=1, max_length=100),
    category: str = Query(min_length=1, max_length=100),
    horizon: int = Query(default=5),
):
    from impact import abnormal_returns
    from bisect import bisect_right

    if horizon not in (1, 5, 10, 20, 60):
        raise HTTPException(422, "Unsupported horizon")
    try:
        source, symbol = lf.mapping(market.registry()[asset])
    except (ValueError, TypeError, KeyError):
        raise HTTPException(422, "No comparable history")
    reference = "bitcoin" if source == "CoinGecko" else "SPY.US"
    if symbol == reference:
        raise HTTPException(422, "Self benchmark")
    selected = [
        r
        for r in store.records(observed.QUEUE, limit=3000)
        if r["asset"] == asset
        and r["symbol"] == symbol
        and r["category"] == category
        and r["benchmark"] == reference
    ]

    def bars(key):
        record = store.get_record("live_bars", f"{lf.VERSION}:{source}:{key}")
        return record["bars"] if record else {}

    a, b = bars(symbol), bars(reference)
    days = sorted(a.keys() & b.keys())

    def returns(data):
        return [
            lf.number(data[y]["price"]) / lf.number(data[x]["price"]) - 1
            if (datetime.fromisoformat(y) - datetime.fromisoformat(x)).days <= 5
            else float("nan")
            for x, y in zip(days, days[1:])
        ]

    entries = [
        bisect_right(days, datetime.fromisoformat(r["seen"]).date().isoformat())
        for r in selected
    ]
    report = abnormal_returns(returns(a), returns(b), entries, horizon)
    for event in report.get("events", []):
        event["entry_date"] = days[event["index"]]
    return dict(
        report,
        asset=asset,
        benchmark=reference,
        category=category,
        candidates=len(entries),
        same_session=len(entries) - len(set(entries)),
    )


@router.get("/findings")
def lookup(
    asset: str | None = None,
    category: str | None = None,
    regime: str | None = None,
    q: str = Query(default="", max_length=120),
    quality: float = Query(default=0, ge=0, le=1),
    at: datetime | None = None,
):
    if at and (not at.tzinfo or at > now()):
        raise HTTPException(422, "Invalid cutoff")
    return findings.retrieve(
        at or now(), [asset] if asset else None, category, regime, quality, q, limit=20
    )
