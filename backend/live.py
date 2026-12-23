"""Private, explicitly requested live USD data. No demo fallbacks."""

import asyncio
import hashlib
import json
import os
import re
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, StrictBool, model_validator

import live_book as ledger
import live_context
import live_features
import live_market as market
import live_profiles
import economic_calendar
import portfolio_chat
import portfolio_profile
import regimes
import store
import transport
import usage
import spending
import push
import nightly
import factory
import comparisons
import financial_analysis
import listings
import knowledge
import findings
import quant_lab
import research_lab
import numpy as np
import quant_validation
import analysis_contract
import live_nav

Book = Annotated[str, Query(pattern=r"^[a-zA-Z0-9_-]{1,40}$")]
UTC = timezone.utc


class Request(BaseModel, extra="forbid", allow_inf_nan=False):
    pass


class Candidate(Request):
    asset_id: str = Field(min_length=1, max_length=100)
    amount_usd: float = Field(gt=0, le=1e12)
    funding: Literal["additional", "rebalance", "cash"] = "additional"


VisiblePositions = Annotated[dict[Annotated[str, Field(min_length=1,max_length=100,pattern=r"^[a-zA-Z0-9._:/-]+$")], Annotated[float, Field(gt=0, le=1e12, allow_inf_nan=False)]], Field(max_length=50)]


class BrowserPositions(Request):
    visible_positions: VisiblePositions


class BrowserOptimization(BrowserPositions):
    min_weight: float = Field(default=0,ge=0,le=1)
    max_weight: float = Field(default=1,ge=0,le=1)
    max_turnover: float | None = Field(default=None,ge=0,le=1)
    cost_bps: float | None = Field(default=None,ge=0,le=1000)


class BrowserRiskValidation(BrowserPositions):
    window: int = Field(default=120,ge=60,le=2000)
    confidence: Literal[.95,.99] = .95


class BrowserNews(BrowserPositions):
    demo: StrictBool = False
    event_id: str | None = Field(default=None, min_length=1, max_length=120)


class BrowserEventScenario(BrowserPositions):
    event_id: str = Field(min_length=1,max_length=120)
    revision: str = Field(min_length=1,max_length=120)
    shocks: dict[str, Annotated[float,Field(gt=-1,le=1,allow_inf_nan=False)]] | None = Field(default=None,min_length=1,max_length=50)
    assumption_note: str | None = Field(default=None,min_length=15,max_length=500)
    horizon: Literal[1,5,20] = 5
    paths: int = Field(default=5000,ge=1000,le=10000)
    seed: int = Field(default=42,ge=0,le=2**32-1)

    @model_validator(mode="after")
    def paired_assumption(self):
        if (self.shocks is None) != (self.assumption_note is None):
            raise ValueError("Provide both a manual shock and its assumption, or neither")
        return self


class BrowserSimulation(BrowserPositions):
    simulation: Candidate


class AnalyticalQuestion(portfolio_chat.Question):
    event_revision: str | None = Field(default=None,min_length=1,max_length=120)
    visible_positions: VisiblePositions = Field(default_factory=dict)
    event_id: str | None = Field(default=None, min_length=1, max_length=120)
    simulation: Candidate | None = None
    holding: str | None = Field(default=None, min_length=1, max_length=100)


class Explanation(Request):
    uid: str = Field(min_length=1, max_length=120)
    mode: Literal["context", "local", "claude"] = "context"
    consent: StrictBool = False


class Rules(Request):
    enabled: StrictBool = False
    minimum: float = Field(default=0.15, ge=0, le=1)
    quiet_from: int = Field(default=22, ge=0, le=23)
    quiet_until: int = Field(default=6, ge=0, le=23)
    daily_limit: int = Field(default=5, ge=1, le=20)


def preferences(book):
    return Rules.model_validate(store.get_record("live_rules", book) or {})


def notify(book, items):
    rules = preferences(book)
    now = datetime.now(UTC)
    a, b = rules.quiet_from, rules.quiet_until
    quiet = a <= now.hour < b if a <= b else now.hour >= a or now.hour < b
    if not rules.enabled or quiet:
        return
    kind = "live_alerts:" + book
    # Reserve the daily allowance and alert ID under the same lock as outbox
    # enqueue. Multiple schedulers cannot publish a duplicate cluster alert.
    devices = store.records("push:" + book, limit=10)
    with store.database(serialized=True) as sql:
        history = [json.loads(r[0]) for r in sql(
            "SELECT payload FROM archive WHERE kind=?", (kind,))]
        known = {r["uid"]: r for r in history}
        remaining = rules.daily_limit - sum(x["at"][:10] == now.date().isoformat() for x in history)
        fresh, revisions = {}, {}
        for item in sorted(items, key=lambda x: x.get("importance") or 0, reverse=True):
            if item.get("stale") or not item.get("importance") or item["importance"] < rules.minimum:
                continue
            if (now - datetime.fromisoformat(item.get("last_published", item["published"]))).total_seconds() > 86400:
                continue
            group = item["id"] if item.get("revision") else item["published"][:10] + item["category"] + str(sorted(item["symbols"]))
            key = hashlib.sha256(group.encode()).hexdigest()
            if key in fresh:
                continue
            previous = known.get(key)
            if previous:
                if item.get("revision") and (previous.get("revision") != item["revision"] or abs(previous["importance"]-item["importance"]) >= .1):
                    revisions[key] = dict(previous, revision=item["revision"], title=item["title"],
                                          importance=item["importance"], updated_at=now.isoformat(),
                                          reason="Udokumentowane powiązania z pozycjami; nie prognoza ceny.")
                continue
            if len(fresh) >= remaining:
                continue
            fresh[key] = dict(uid=key, event=item["id"], title=item["title"], at=now.isoformat(),
                              source=item["source"], importance=item["importance"], read=False,
                              revision=item.get("revision"), reason="Udokumentowane powiązania z pozycjami; nie prognoza ceny.")
        store.archive_in(sql, kind, revisions)
        if fresh:
            store.archive_in(sql, kind, fresh)
            push.enqueue(sql, book, devices, int(now.timestamp()))
            return True


async def dashboard(book, refresh=False):
    rows = await asyncio.to_thread(ledger.trades, book)
    ids = await asyncio.to_thread(ledger.positions, rows)
    assets = await asyncio.to_thread(market.registry)
    quotes = await market.batch(ids, assets, refresh)
    report = await asyncio.to_thread(ledger.value, rows, quotes)
    report.update(quotes=quotes, book=book, mode="live", trades=rows)
    for position in report["holdings"]:
        asset = assets.get(position["asset_id"], {})
        position["name"] = asset.get("name")
        position["ticker"] = asset.get("ticker")
    report["revision"] = hashlib.sha256(repr(rows).encode()).hexdigest()
    nav_key = "live_nav:" + book + ":" + report["revision"]
    if refresh and ids and report["status"] == "success":
        stamp = report["as_of"]
        store.archive(
            nav_key,
            {
                stamp[:16]: dict(
                    at=stamp,
                    value=report["total_usd"],
                    net=report["net_flows_usd"],
                    source="live_quote",
                    method=report["method"],
                )
            },
        )
    report["nav"] = sorted(store.records(nav_key, limit=500), key=lambda r: r["at"])
    return report


def monitor_news(alerts_enabled):
    return alerts_enabled or os.getenv("LIVE_MONITOR_NEWS", "0") == "1"


def news_weights(weights, registry, empty):
    if weights or not empty:
        return weights
    result = {}
    for ticker, name, weight, kind, mic in (
        ("NVDA", "NVIDIA", .4, "equity", "XNAS"),
        ("AAPL", "Apple", .35, "equity", "XNAS"),
        ("BTC", "Bitcoin", .25, "crypto", ""),
    ):
        for key in list(registry):
            if registry[key].get("ticker", "").upper() == ticker:
                del registry[key]
        key = "NEWS_SAMPLE:" + ticker
        registry[key] = dict(id=key, ticker=ticker, name=name, kind=kind,
                             currency="USD", mic=mic, exchange="NASDAQ" if mic else "",
                             providers={})
        result[key] = weight
    return result


async def scheduled(minutes, cap):
    # News must continue even with an empty book or unavailable quotes.
    while True:
        status = "failed"
        news_status = "disabled"
        weights = {}
        items = []
        enabled = False
        try:
            enabled = preferences("main").enabled
            count = len(ledger.positions(ledger.trades("main")))
            if 0 < count <= cap:
                report = await dashboard("main", True)
                status = report["status"]
                if status == "success":
                    weights = report["weights"]
                elif enabled:
                    items.append(
                        nightly.alert(
                            "stale",
                            "Niepełna lub nieaktualna wycena. Sprawdź źródła.",
                            {},
                            market.now().isoformat(),
                        )
                    )
            else:
                status = "empty" if not count else "over_limit"
        except Exception:
            import logging

            logging.getLogger(__name__).warning("Live valuation failed")
        if monitor_news(enabled):
            try:
                registry = market.registry()
                context_weights = news_weights(weights, registry, False)
                news = await live_context.headlines(context_weights, registry)
                news_status = news.get("status", "unknown")
                if weights:
                    items.extend(news["items"])
            except Exception:
                news_status = "failed"
        if weights:
            try:
                items.extend(await nightly.close_jobs(weights, market.registry()))
            except Exception:
                import logging

                logging.getLogger(__name__).warning("Daily analysis failed")
        try:
            if enabled and notify("main", items):
                await push.dispatch("main", retry=True)
            store.archive(
                "live_schedule",
                {"main": dict(status=status, news_status=news_status, at=market.now().isoformat())},
            )
        except Exception:
            import logging

            logging.getLogger(__name__).warning("Live schedule persistence failed")
        await asyncio.sleep(minutes * 60)


async def retry_push():
    while True:
        await asyncio.sleep(30)
        try:
            rules = preferences("main")
            hour = datetime.now(UTC).hour
            a, b = rules.quiet_from, rules.quiet_until
            quiet = a <= hour < b if a <= b else hour >= a or hour < b
            if rules.enabled and not quiet:
                await push.dispatch("main", retry=True)
        except Exception:
            import logging

            logging.getLogger(__name__).warning("Push retry failed")


@asynccontextmanager
async def lifespan(app):
    builder = asyncio.create_task(factory.worker())
    try:
        minutes = int(os.getenv("LIVE_REFRESH_MINUTES", "0"))
        cap = int(os.getenv("LIVE_MAX_ASSETS", "0"))
    except ValueError:
        minutes = cap = 0
    task = (
        asyncio.create_task(scheduled(minutes, cap))
        if minutes >= 15 and 1 <= cap <= 50
        else None
    )
    delivery = (
        asyncio.create_task(retry_push()) if os.getenv("CLARITY_VAPID_KEY") else None
    )
    try:
        yield
    finally:
        builder.cancel()
        await asyncio.gather(builder, return_exceptions=True)
        if delivery:
            delivery.cancel()
            await asyncio.gather(delivery, return_exceptions=True)
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


router = APIRouter(prefix="/live", tags=["Live USD"], lifespan=lifespan)


@router.get("/search")
async def search(
    q: str = Query(min_length=1, max_length=80),
    kind: Literal["registry", "equity", "crypto", "sec"] = "registry",
):
    if not q.strip():
        raise HTTPException(422, "Enter search term")
    try:
        items = await market.discover(q.strip(), kind)
        return dict(status="success" if items else "no_matches", items=items)
    except market.IntegrationUnavailable as exc:
        return dict(
            status="rate_limited" if "429" in str(exc) else "provider_unavailable",
            items=[],
        )
    except (ValueError, TypeError, KeyError, AttributeError):
        return dict(status="invalid_response", items=[])


def listing(asset_id):
    row = market.registry().get(asset_id)
    if not row:
        raise HTTPException(404, "Unknown listing")
    return row


@router.get("/quote")
async def quote(asset_id: str):
    return await market.get_quote(listing(asset_id))


@router.get("/dashboard-quotes")
async def dashboard_quotes(ids: str = "NVDA,AAPL,BTC"):
    # Explicit identities for the legacy dashboard's supported instruments.
    assets = {
        "NVDA": dict(id="TD:XNAS:NVDA", ticker="NVDA", kind="equity", currency="USD", mic="XNAS", providers={"twelve":"NVDA","eod":"NVDA.US"}),
        "AAPL": dict(id="TD:XNAS:AAPL", ticker="AAPL", kind="equity", currency="USD", mic="XNAS", providers={"twelve":"AAPL","eod":"AAPL.US"}),
        "BTC": dict(id="CG:bitcoin", ticker="BTC", kind="crypto", currency="USD", providers={"coingecko":"bitcoin"}),
    }
    requested = list(dict.fromkeys(ids.split(",")))
    if len(requested) > 50:
        raise HTTPException(422, "Maximum 50 instruments")
    registry = await asyncio.to_thread(market.registry)
    selected = {}
    for key in requested:
        asset = registry.get(key)
        if key in assets:
            reference = assets[key]
            matches = [
                row for row in registry.values()
                if row.get("ticker") == reference["ticker"]
                and row.get("kind") == reference["kind"]
                and row.get("currency") == "USD"
                and (row.get("providers", {}).get("coingecko") == "bitcoin"
                     if key == "BTC" else row.get("mic") == "XNAS")
            ]
            asset = registry.get(reference["id"]) or (matches[0] if len(matches) == 1 else reference)
        if asset and asset.get("kind") in ("equity", "crypto"):
            selected[key] = asset
    rows = await market.batch([a["id"] for a in selected.values()], {a["id"]: a for a in selected.values()})
    return {"quotes": {
        key: rows.get(selected[key]["id"], {"status": "missing", "price_usd": None})
        if key in selected else {"status": "missing", "price_usd": None}
        for key in requested
    }}


@router.get("/dashboard-history")
async def dashboard_history(id: str, days: int = 365):
    if days not in (30, 90, 180, 365):
        raise HTTPException(422, "Invalid period")
    aliases = {"BTC": ("CoinGecko", "bitcoin"), "NVDA": ("EODHD", "NVDA.US"), "AAPL": ("EODHD", "AAPL.US")}
    try:
        if id in aliases:
            source, symbol = aliases[id]
        else:
            source, symbol = live_features.mapping(listing(id))
        today = datetime.now(UTC).date()
        record, stale = await live_features.history(source, symbol, today)
        start = (today - timedelta(days=days)).isoformat()
        marks = live_nav.raw_marks(record, source, symbol, today, shift_crypto=False)
        points = [{"at": day + "T00:00:00Z", "price": float(price)}
                  for day, price in sorted(marks.items()) if day >= start]
        if len(points) < 2:
            raise ValueError("Insufficient history")
        return {"points": points, "source": source, "stale": stale}
    except (ValueError, KeyError, TypeError, live_features.providers.IntegrationUnavailable):
        raise HTTPException(503, "History unavailable")


class BrowserHistoryMarks(Request):
    ids: list[Annotated[str, Field(min_length=1,max_length=100,pattern=r"^[a-zA-Z0-9._:/-]+$")]] = Field(max_length=50)


@router.post("/dashboard-history-marks")
async def browser_history_marks(req: BrowserHistoryMarks):
    """Only public instrument IDs are sent to the private API; ledger stays local."""
    today = datetime.now(UTC).date()
    available = browser_registry(await asyncio.to_thread(market.registry))
    try:
        async with asyncio.timeout(90):
            series, sources, unavailable = await live_nav.instrument_marks(req.ids, available, today)
            fx, fx_stale = await live_features.history("EODHD", "USDPLN.FOREX", today, 366)
            rates = live_nav.raw_marks(fx, "EODHD", "USDPLN.FOREX", today)
            return dict(status="partial" if unavailable or fx_stale or not rates else "success",
                        as_of=str(today-timedelta(days=1)), currency="USD", fx_currency="PLN_per_USD",
                        series={k:{d:float(v) for d,v in rows.items()} for k,rows in series.items()},
                        sources=sources, unavailable=unavailable,
                        fx={d:float(v) for d,v in rates.items()}, fx_source=dict(source="EODHD",symbol="USDPLN.FOREX",
                        retrieved=fx["retrieved"],stale=fx_stale), basis="raw_historical_marks_not_account_nav")
    except (TimeoutError, KeyError, ValueError, TypeError, live_features.providers.IntegrationUnavailable):
        return dict(status="provider_unavailable",series={},fx={},unavailable=req.ids)


@router.get("/profile")
async def profile(asset_id: str):
    return await live_profiles.profile(listing(asset_id))


@router.get("/dashboard-profile")
async def dashboard_profile(id: str):
    available = browser_registry(await asyncio.to_thread(market.registry))
    asset = available.get(id)
    if not asset:
        raise HTTPException(404, "Unknown listing")
    row = await live_profiles.profile(asset)
    return dict(row, annual_comparison=portfolio_chat.chat_evidence.fundamental_trends(row))


@router.get("/portfolio")
async def portfolio(book: Book = "main"):
    return await dashboard(book)


@router.post("/refresh")
async def refresh(book: Book = "main"):
    return await dashboard(book, True)


@router.post("/trades")
def record(trade: ledger.Trade, book: Book = "main"):
    if trade.asset_id != "CASH":
        destination = listing(trade.asset_id)
        if trade.parent_id:
            source = listing(trade.parent_id)
            if (
                source.get("kind") != "equity"
                or destination.get("kind") != "equity"
                or (
                    source.get("mic")
                    and source["mic"] == destination.get("mic")
                    and source.get("ticker") == destination.get("ticker")
                )
            ):
                raise HTTPException(422, "Expected two distinct equity listings")
    ledger.append(book, trade)
    return dict(status="success", uid=trade.uid)


@router.post("/corrections")
def correct(change: ledger.Correction, book: Book = "main"):
    ledger.correct(book, change)
    return dict(status="success")


async def current(book):
    p = await dashboard(book)
    if p["status"] != "success" or not p["weights"]:
        raise HTTPException(409, "Refresh all open holdings first")
    return p


@router.post("/risk")
async def risk(book: Book = "main"):
    p = await current(book)
    registry = await asyncio.to_thread(market.registry)
    result = await live_features.analyze(p["weights"], registry)
    if result["status"] == "success":
        import pressure

        if "fear" in result.get("metrics", {}) and result.get("as_of"):
            result["pressure"] = await asyncio.to_thread(
                pressure.assess, result, p["weights"], registry, book
            )
        result["screen"] = await asyncio.to_thread(
            live_features.screen, p["weights"], registry, datetime.now(UTC).date()
        )
    return dict(result, weight_basis="invested_instruments_only", cash_usd=p["cash_usd"],
                invested_usd=p["invested_usd"], account_total_usd=p["total_usd"], portfolio_revision=p["revision"])


@router.post("/simulate")
async def simulate(c: Candidate, book: Book = "main"):
    p = await current(book)
    rows = await asyncio.to_thread(market.registry)
    if c.asset_id in rows and rows[c.asset_id].get("activity", "active") != "active":
        raise HTTPException(422, "Inactive listing")
    if c.asset_id not in rows:
        raise HTTPException(404, "Unknown listing")
    amount = c.amount_usd
    invested = sum(x["value_usd"] for x in p["holdings"])
    if (c.funding == "cash" and amount > p["cash_usd"]) or (
        c.funding == "rebalance" and amount > invested
    ):
        raise HTTPException(422, "Insufficient funds")
    fraction = amount / (invested if c.funding == "rebalance" else invested + amount)
    after = {k: v * (1 - fraction) for k, v in p["weights"].items()}
    after[c.asset_id] = after.get(c.asset_id, 0) + fraction
    result = await live_features.analyze(p["weights"], rows, after=after)
    result.update(funding=c.funding, amount_usd=amount, proposed=after,
                  weight_basis="invested_instruments_only", portfolio_revision=p["revision"],
                  invested_usd_before=invested,invested_usd_after=invested+(amount if c.funding!="rebalance" else 0),
                  cash_usd_before=p["cash_usd"],cash_usd_after=p["cash_usd"]-(amount if c.funding=="cash" else 0))
    return result


@router.get("/news")
async def archived_news(book: Book = "main"):
    p = await dashboard(book)
    weights = p["weights"] if p["status"] == "success" else {}
    registry = market.registry()
    actual = weights
    weights = news_weights(weights, registry, not p["holdings"])
    items = await asyncio.to_thread(live_context.recent_items, weights, registry)
    return dict(items=items, basis="sample_weights" if weights and not actual else "current_weights", source="archive", revision=p["revision"],
                weights=weights, history=await asyncio.to_thread(portfolio_chat.snapshot, actual))


def browser_registry(registry):
    available = dict(registry)
    for ticker, kind, mapping in (
        ("NVDA", "equity", {"eod": "NVDA.US", "twelve": "NVDA", "sec": "1045810"}),
        ("AAPL", "equity", {"eod": "AAPL.US", "twelve": "AAPL", "sec": "320193"}),
        ("BTC", "crypto", {"coingecko": "bitcoin"}),
    ):
        available.setdefault(ticker, dict(id=ticker, ticker=ticker, name={"NVDA":"NVIDIA","AAPL":"Apple","BTC":"Bitcoin"}[ticker], kind=kind, currency="USD", mic="XNAS" if kind=="equity" else None, providers=mapping))
    return available


def visible_valuation(visible_positions, quotes):
    positions = {}
    for key, units in visible_positions.items():
        row = quotes.get(key, {})
        price = row.get("price_usd")
        value = units * price if type(price) in (int, float) and np.isfinite(price) and price > 0 and row.get("status") == "success" else None
        if value is not None and (not np.isfinite(value) or value <= 0):
            value = None
        positions[key] = dict(units=units, value_usd=value, status=row.get("status", "missing"))
    missing = [k for k, v in positions.items() if v["value_usd"] is None]
    total = sum(v["value_usd"] for v in positions.values()) if positions and not missing else None
    if total is not None and not np.isfinite(total):
        total = None
    weights = {k: v["value_usd"]/total for k, v in positions.items()} if total else {}
    snapshot_id = hashlib.sha256(json.dumps([sorted(visible_positions.items()),
        {k: {f: quotes.get(k, {}).get(f) for f in ("price_usd", "status", "observed_at", "source")}
         for k in sorted(visible_positions)}], sort_keys=True, default=str).encode()).hexdigest()
    return dict(
        snapshot_id=snapshot_id, basis="pozycje widoczne w aplikacji", positions=positions, total_usd=total,
        weight_basis="invested_instruments_only", cash_status="not_supplied_by_browser",
        weights=weights, capital_hhi=sum(w*w for w in weights.values()) if weights else None,
        data_status="available" if weights else "empty" if not positions else "insufficient_evidence",
        stale=any(v["status"] == "stale" for v in positions.values()), missing=missing,
    )


async def browser_snapshot(positions):
    available = browser_registry(await asyncio.to_thread(market.registry))
    ids = [k for k in positions if k in available]
    quotes = (await dashboard_quotes(",".join(ids)))["quotes"] if ids else {}
    return available, visible_valuation(positions, quotes)


async def simulate_visible(c, available, valuation, quotes=None):
    """Compare the visible instrument portfolio, never the private ledger.
    Cash is excluded: the browser's PLN ledger cannot attest USD liquidity.
    """
    base = dict(basis="browser_weights", snapshot_id=valuation["snapshot_id"], weight_basis="invested_instruments_only",
                cash_status="not_supplied_by_browser", **c.model_dump())
    def failure(status, reason, **extra):
        return analysis_contract.attach(dict(base, status=status, reason=reason, **extra),valuation["snapshot_id"],"investment_simulation",extra=c.model_dump())

    asset = available.get(c.asset_id)
    if not asset or asset.get("activity", "active") != "active":
        return failure("insufficient_evidence", "unknown_or_inactive_listing")
    if c.funding == "cash":
        return failure("requires_parameters", "cash_usd_unverified")
    weights, total = valuation["weights"], valuation["total_usd"]
    if not weights or not total:
        return failure("insufficient_evidence", "incomplete_valuation", missing=valuation["missing"])
    if c.funding == "rebalance" and c.amount_usd > total:
        return failure("requires_parameters", "insufficient_funds", total_usd=total)
    quote = (quotes or {}).get(c.asset_id)
    if c.asset_id not in weights:
        if quote is None:
            quote = (await dashboard_quotes(c.asset_id))["quotes"].get(c.asset_id, {})
        if not visible_valuation({c.asset_id: 1}, {c.asset_id: quote})["weights"]:
            return failure("insufficient_evidence", "candidate_quote_unavailable", missing=[c.asset_id])
    fraction = c.amount_usd / (total if c.funding == "rebalance" else total+c.amount_usd)
    proposed = {k: v*(1-fraction) for k,v in weights.items()}
    proposed[c.asset_id] = proposed.get(c.asset_id, 0) + fraction
    report = await live_features.analyze(weights, available, after=proposed)
    return analysis_contract.attach(dict(report, **base, total_usd=total, proposed=proposed),valuation["snapshot_id"],"investment_simulation",extra=c.model_dump())


@router.post("/dashboard-simulation")
async def browser_simulation(req: BrowserSimulation):
    try:
        async with asyncio.timeout(90):
            available, valuation = await browser_snapshot(req.visible_positions)
            return await simulate_visible(req.simulation, available, valuation)
    except TimeoutError:
        return dict(status="provider_unavailable", basis="browser_weights")


async def historical_panel(weights, available):
    """Common verified sample, shared by browser API and local AI tools."""
    if not weights or len(weights) > 50:
        return {"status": "insufficient_evidence"}
    ids = sorted(weights)
    today = datetime.now(UTC).date()
    try:
        mappings = [live_features.mapping(available[k]) for k in ids]
        if len(set(mappings)) != len(ids):
            return {"status": "insufficient_evidence", "reason": "duplicate_listing"}
        records = await asyncio.gather(*(live_features.history(*pair, today) for pair in mappings), return_exceptions=True)
        if any(isinstance(row, Exception) for row in records):
            return {"status": "provider_unavailable"}
        if any(fallback or (today-date.fromisoformat(max(record["bars"]))).days > (2 if record["source"] == "CoinGecko" else 5) for record, fallback in records):
            return {"status": "stale"}
        series = {k: live_features.history_series(record,*pair,today) for k,(record,_),pair in zip(ids,records,mappings)}
        panel = live_features.aligned_returns(series, str(today-timedelta(days=1)))
        if len(panel["dates"]) < 60 or panel["quality"]["largest_gap"] > 10 or (today-date.fromisoformat(panel["dates"][-1])).days > 5:
            return {"status": "insufficient_evidence"}
        sources = {k: {"source": record["source"], "symbol":record["symbol"], "last":max(series[k]),
                      "retrieved":record["retrieved"], "return_basis":"adjusted_close" if record["source"]=="EODHD" else "crypto_usd_price",
                      "data_hash":hashlib.sha256(json.dumps(series[k],sort_keys=True,allow_nan=False).encode()).hexdigest()}
                   for k,(record,_) in zip(ids,records)}
        if any((record["source"],record["symbol"])!=pair for (record,_),pair in zip(records,mappings)):
            return {"status":"insufficient_evidence","reason":"history_identity_mismatch"}
        # Exactly the sampled returns, aligned calendar, weights and provenance.
        receipt = hashlib.sha256(json.dumps([panel,weights,sources,live_features.METHOD],
                                           sort_keys=True,allow_nan=False).encode()).hexdigest()
        return dict(panel, status="success", sources=sources, panel_receipt=receipt)
    except (ValueError, KeyError, TypeError, ArithmeticError, IndexError):
        return {"status": "insufficient_evidence"}


async def optimize_weights(weights, available, *, min_weight=0., max_weight=1., max_turnover=None, cost_bps=None, panel=None):
    if len(weights) < 2:
        return {"status": "insufficient_evidence", "reason":"at_least_two_assets"}
    panel = await historical_panel(weights, available) if panel is None else panel
    if panel["status"] != "success":
        return panel
    ids = panel["assets"]
    data = np.asarray(panel["returns"])
    w = np.asarray([weights[k] for k in ids])
    try:
        fit = await asyncio.to_thread(quant_validation.minimum_variance,w,data,min_weight=min_weight,
                                      max_weight=max_weight,max_turnover=max_turnover)
    except (ValueError,ArithmeticError,np.linalg.LinAlgError) as exc:
        return {"status":"insufficient_evidence","reason":str(exc)}
    target = np.asarray(fit["target"])
    try:
        result = await asyncio.to_thread(live_features.compute_panel,panel,weights,dict(zip(ids,target.tolist())),available)
    except (ValueError,ArithmeticError,np.linalg.LinAlgError):
        return {"status":"insufficient_evidence","reason":"risk_panel_invalid"}
    result.update(status="success",methodology=live_features.METHOD,sources=panel["sources"])
    before = result["metrics"]["volatility"]
    after = result["after"]["metrics"]["volatility"]
    if fit["in_sample_improvement"] and after > before + 1e-8:
        return {"status":"insufficient_evidence", "reason":"optimization_not_improved"}
    return {**{k:result.get(k) for k in ("status","as_of","start","observations","metrics","after","delta","quality","methodology","sources","weights")}, "target":dict(zip(ids,target.tolist())), "panel_receipt":panel["panel_receipt"], "objective":"long-only minimum variance, existing assets, fully invested", "solver":fit, "cost_bps":cost_bps, "estimated_cost_fraction":fit["gross_trade_fraction"]*cost_bps/10000 if cost_bps is not None else None, "limitations":"in-sample estimate; no return target, taxes or execution; not a trade recommendation"}


async def project_weights(weights, total, available, *, cash_usd=0, cash_known=False, panel=None):
    if (not total or not 0 < total <= 1e15 or type(cash_usd) not in (int,float) or not np.isfinite(cash_usd) or not 0 <= cash_usd < total):
        return {"status":"insufficient_evidence"}
    panel = await historical_panel(weights, available) if panel is None else panel
    if panel["status"] != "success":
        return panel
    w = [weights[k] for k in panel["assets"]]
    try:
        plan = quant_lab.Plan(weights=w, target=[1/len(w)]*len(w), returns=panel["returns"], initial=total-cash_usd, months=3, inflation=0, fee=0)
        result = await asyncio.to_thread(quant_lab.project, plan)
    except (ValueError, ArithmeticError):
        return {"status":"insufficient_evidence"}
    # Cash is a known fixed amount, not a risky investment. Translation of
    # every path by the same cash value commutes with portfolio quantiles.
    if cash_usd:
        for period in result["history"]:
            for key in ("real","real_extended"):
                period[key] = [[v+cash_usd for v in row] for row in period[key]]
    return dict(result, status="success", as_of=panel["dates"][-1], start=panel["dates"][0], observations=len(panel["dates"]),
                sources=panel["sources"],panel_receipt=panel["panel_receipt"], initial_usd=total,
                invested_usd=total-cash_usd, cash_usd=cash_usd if cash_known else None,
                cash_policy="fixed_idle_usd_no_interest" if cash_known else "browser_cash_not_supplied_excluded",
                method="historical paired block bootstrap, 21 common observations per model month",
                assumptions="current allocation versus equal weights in invested sleeve, monthly rebalance of invested sleeve, no flows, fees or inflation; not event-conditioned or calibrated forecast")


@router.post("/dashboard-optimization")
async def browser_optimization(req: BrowserOptimization):
    try:
        async with asyncio.timeout(90):
            available, valuation = await browser_snapshot(req.visible_positions)
            result = await optimize_weights(valuation["weights"], available,min_weight=req.min_weight,max_weight=req.max_weight,max_turnover=req.max_turnover,cost_bps=req.cost_bps)
            return analysis_contract.attach(result, valuation["snapshot_id"], "optimization", extra=req.model_dump(exclude={"visible_positions"}))
    except TimeoutError:
        return dict(status="provider_unavailable", basis="browser_weights")


@router.post("/dashboard-risk-validation")
async def browser_risk_validation(req: BrowserRiskValidation):
    try:
        async with asyncio.timeout(90):
            available, valuation = await browser_snapshot(req.visible_positions)
            weights = valuation["weights"]
            panel = await historical_panel(weights, available)
            if panel["status"] != "success":
                return panel
            result = await asyncio.to_thread(quant_validation.risk_backtest,
                [weights[k] for k in panel["assets"]],panel["returns"],window=req.window,confidence=req.confidence)
            return dict(result,basis="browser_weights",snapshot_id=valuation["snapshot_id"],panel_receipt=panel["panel_receipt"],
                        sources=panel["sources"],dates=panel["dates"],weight_basis="invested_instruments_only")
    except TimeoutError:
        return dict(status="provider_unavailable",basis="browser_weights")


class BrowserOptimizationValidation(BrowserOptimization):
    window: int = Field(default=120,ge=60,le=2000)
    horizon: int = Field(default=21,ge=5,le=63)


class BrowserSimulationValidation(BrowserPositions):
    window: int = Field(default=120,ge=60,le=2000)
    horizon: Literal[1,5,20] = 20
    paths: int = Field(default=1000,ge=1000,le=5000)
    block: int = Field(default=5,ge=1,le=20)
    seed: int = Field(default=42,ge=0,le=2**32-1)


async def dashboard_research(req,fn,**kwargs):
    try:
        async with asyncio.timeout(90):
            available, valuation = await browser_snapshot(req.visible_positions)
            weights = valuation["weights"]
            panel = await historical_panel(weights,available)
            if panel["status"]!="success":
                return panel
            if fn is quant_validation.optimization_backtest:
                kwargs["annualization"]=365 if all(available[k].get("kind")=="crypto" for k in weights) else 252
            result=await asyncio.to_thread(fn,[weights[k] for k in panel["assets"]],panel["returns"],**kwargs)
            return dict(result,basis="browser_weights",snapshot_id=valuation["snapshot_id"],panel_receipt=panel["panel_receipt"],
                        sources=panel["sources"],dates=panel["dates"],weight_basis="invested_instruments_only")
    except TimeoutError:
        return dict(status="provider_unavailable",basis="browser_weights")
    except (ValueError,ArithmeticError,np.linalg.LinAlgError) as exc:
        return dict(status="insufficient_evidence",reason=str(exc),basis="browser_weights")


@router.post("/dashboard-optimization-validation")
async def browser_optimization_validation(req: BrowserOptimizationValidation):
    return await dashboard_research(req,quant_validation.optimization_backtest,window=req.window,horizon=req.horizon,
                                   min_weight=req.min_weight,max_weight=req.max_weight,max_turnover=req.max_turnover,cost_bps=req.cost_bps)


@router.post("/dashboard-simulation-validation")
async def browser_simulation_validation(req: BrowserSimulationValidation):
    return await dashboard_research(req,quant_validation.simulation_backtest,window=req.window,horizon=req.horizon,
                                   paths=req.paths,block=req.block,seed=req.seed)


@router.post("/dashboard-future")
async def browser_future(req: BrowserPositions):
    try:
        async with asyncio.timeout(90):
            available, valuation = await browser_snapshot(req.visible_positions)
            result = await project_weights(valuation["weights"], valuation["total_usd"], available)
            return analysis_contract.attach(result, valuation["snapshot_id"], "future")
    except TimeoutError:
        return dict(status="provider_unavailable", basis="browser_weights")


def cached_event_panel(weights,registry):
    """Same adjusted USD inputs and common close aligner as Future Lab.
    No extra provider queries for an event scenario."""
    today=datetime.now(UTC).date()
    series,sources={},{}
    try:
        mappings={k:live_features.mapping(registry[k]) for k in sorted(weights)}
        if not mappings or len(set(mappings.values()))!=len(mappings):
            raise ValueError()
        keys={k:f"{live_features.VERSION}:{p}:{symbol}" for k,(p,symbol) in mappings.items()}
        records=store.batch("live_bars",keys.values())
        for k,(provider,symbol) in mappings.items():
            row=records[keys[k]]
            if row["source"]!=provider or row["symbol"]!=symbol or not row.get("retrieved"):
                raise ValueError()
            last=max(row["bars"])
            if (today-date.fromisoformat(last)).days>(2 if provider=="CoinGecko" else 5) or datetime.fromisoformat(row["retrieved"])>datetime.now(UTC):
                raise ValueError()
            series[k]=live_features.history_series(row,provider,symbol,today)
            sources[k]=dict(source=provider,symbol=symbol,retrieved=row["retrieved"],last=last,
                            data_hash=hashlib.sha256(json.dumps(series[k],sort_keys=True).encode()).hexdigest())
        panel=live_features.aligned_returns(series,str(today-timedelta(days=1)))
        if len(panel["dates"])<60 or panel["quality"]["largest_gap"]>10 or (today-date.fromisoformat(panel["dates"][-1])).days>5:
            raise ValueError()
        return dict(panel,status="success",sources=sources)
    except (ValueError,TypeError,KeyError,ArithmeticError):
        return dict(status="insufficient_evidence",reason="missing_stale_or_unaligned_adjusted_usd_history")


@router.post("/dashboard-news-scenario")
async def browser_news_scenario(req: BrowserEventScenario):
    """Research-only automatic assessment or explicit hypothesis. No private scenario is persisted or sent to AI."""
    available,v=await browser_snapshot(req.visible_positions)
    weights=v["weights"]
    base=dict(basis="browser_weights",snapshot_id=v["snapshot_id"],event_id=req.event_id)
    row=store.get_record(live_context.ARCHIVE,req.event_id)
    if not row:
        raise HTTPException(404,"Unknown event")
    if req.revision!=row.get("revision"):
        raise HTTPException(409,"Event revision changed")
    if not weights or not v["total_usd"] or v["missing"]:
        return dict(base,status="insufficient_evidence",scenario_level="C",reason="incomplete_valuation",missing=v["missing"])
    if req.shocks is None:
        import news_calibration
        research=await asyncio.to_thread(news_calibration.reviewed_joint,row,weights,req.horizon,datetime.fromisoformat(row["published"]))
        return dict(base,revision=req.revision,status="insufficient_evidence",scenario_level="C",
                    reason="empirical_scenario_not_validated",research=research,
                    explanation="Brak potwierdzonej kalibracji dla bieżącej ceny. Nie szacujemy wpływu liczbowo.")
    registry=market_scope_registry(available,req.visible_positions)
    exposure=await asyncio.to_thread(live_context._exposure,row,weights,registry,live_context._index(registry),store.records("edges"))
    if not set(req.shocks)<=set(exposure["symbols"]) & set(weights):
        raise HTTPException(422,"Shock requires a linked held asset")
    panel=await asyncio.to_thread(cached_event_panel,weights,registry)
    if panel["status"]!="success":
        return dict(base,scenario_level="C",**panel)
    ids=panel["assets"]
    try:
        result=await asyncio.to_thread(quant_lab.event_project,[weights[k] for k in ids],panel["returns"],v["total_usd"],
            [req.shocks.get(k,0) for k in ids],horizon=req.horizon,paths=req.paths,seed=req.seed)
    except (ValueError,ArithmeticError):
        return dict(base,status="insufficient_evidence",scenario_level="C",reason="simulation_invalid")
    result["contributions"]={name:dict(zip(ids,values)) for name,values in result["contributions"].items()}
    # Receipt returned to authorized client only; no portfolio stored in archive.
    result.update(base,revision=row.get("revision"),scenario_level="B",assumptions_origin="explicit_user_hypothesis",
                  assumption_note=req.assumption_note,shocks=req.shocks,assets=ids,sources=panel["sources"],
                  observations=len(panel["dates"]),as_of=panel["dates"][-1],history_quality=panel["quality"])
    result["receipt"]=hashlib.sha256(json.dumps(dict(event_id=req.event_id,revision=req.revision,
        snapshot_id=v["snapshot_id"],initial_usd=v["total_usd"],weights=weights,
        data_hashes={k:panel["sources"][k]["data_hash"] for k in ids},
        shocks=req.shocks,assumption_note=req.assumption_note,horizon=req.horizon,paths=req.paths,
        seed=req.seed,methodology=result["methodology"]),sort_keys=True,allow_nan=False).encode()).hexdigest()
    return result


@router.post("/dashboard-risk")
async def browser_risk(req: BrowserPositions):
    try:
        async with asyncio.timeout(90):
            available, valuation = await browser_snapshot(req.visible_positions)
            if not valuation["weights"]:
                return analysis_contract.attach(dict(status="insufficient_evidence", missing=valuation["missing"]), valuation["snapshot_id"], "portfolio_risk")
            result = await live_features.analyze(valuation["weights"], available)
            return analysis_contract.attach(result, valuation["snapshot_id"], "portfolio_risk")
    except TimeoutError:
        return dict(status="provider_unavailable", basis="browser_weights")


@router.post("/dashboard-news")
async def browser_news(req: BrowserNews):
    # Archive-only read: no private ledger, sample weights, model calls or
    # automatic news-provider requests. Quote retrieval uses the normal cache.
    available, valuation = await browser_snapshot(req.visible_positions)
    weights = valuation["weights"]
    positions = req.visible_positions
    if req.demo:
        if positions:
            raise HTTPException(422, "Demo must not include private positions")
        weights = {"NVDA":.4,"AAPL":.35,"BTC":.25}
        positions = weights
    # Prefer the exact held listing over duplicate registry aliases for
    # matching headlines. Preserve unrelated listings for graph traversal.
    registry = market_scope_registry(available, positions)
    profile = await asyncio.to_thread(portfolio_profile.build, registry, positions, weights, valuation["snapshot_id"], req.demo)
    if req.event_id:
        result = await live_context.explain(req.event_id, weights, registry, "context")
        result["context"]["portfolio_snapshot_id"] = profile["snapshot_id"]
        result["context"]["portfolio_profile"] = profile
        result["context"]["valuation_missing"] = valuation["missing"]
        return result
    items = await asyncio.to_thread(live_context.personalized_items, weights, registry, positions)
    return dict(items=items, portfolio_profile=profile, basis="illustrative_example" if req.demo else "browser_weights", source="archive", snapshot_id=None if req.demo else valuation["snapshot_id"],
                status="success" if weights else "insufficient_evidence" if positions else "no_portfolio", coverage=live_context.newsroom.coverage(),
                upcoming=await asyncio.to_thread(economic_calendar.upcoming),
                upcoming_fomc=await asyncio.to_thread(economic_calendar.fomc_upcoming))


def market_scope_registry(available, positions):
    # Only suppress aliases when identity (including venue or coin slug) is
    # established. Never resolve ambiguous cross-listed tickers by guessing.
    def identity(row):
        if row.get("kind") == "crypto" and row.get("providers", {}).get("coingecko"):
            return ("crypto", row["providers"]["coingecko"])
        if row.get("kind") == "equity" and row.get("mic") and row.get("ticker") and row.get("currency"):
            return ("equity", row["mic"], row["ticker"], row["currency"])
        return None

    held = {identity(available[k]) for k in positions if k in available}
    held.discard(None)
    return {k: v for k,v in available.items() if k in positions or identity(v) not in held}


@router.post("/chat")
async def chat(req: AnalyticalQuestion, book: Book = "main"):
    # Bound the entire request, including market-data preparation and revision checks.
    try:
        async with asyncio.timeout(360):
            return await _chat(req, book)
    except TimeoutError:
        return dict(answer="Przekroczono limit czasu przygotowania analizy. Nie udało się potwierdzić danych lub zakończyć obliczeń. Spróbuj ponownie z węższym pytaniem.", sources={}, status="provider_unavailable", tools={})


async def _chat(req: AnalyticalQuestion, book: Book):
    # Browser holdings form a self-contained snapshot. Never read or reprice
    # the unrelated server ledger for this scope, even for an empty snapshot.
    visible = "visible_positions" in req.model_fields_set
    p = {} if visible else await dashboard(book)
    if not visible and req.revision != p["revision"]:
        raise HTTPException(409, "Portfolio changed")
    registry = await asyncio.to_thread(market.registry)
    available = browser_registry(registry)
    items = []
    if not visible and p["status"] == "success" and p["weights"]:
        items = await asyncio.to_thread(live_context.recent_items, p["weights"], registry)
    facts = {} if visible else await asyncio.to_thread(portfolio_chat.context, p, items)
    if not visible:
        facts["portfel"]["snapshot_id"] = p["revision"]
    from chat_router import resolve_assets, route, user_question

    req = req.model_copy(update={"question":user_question(req.question)})
    # Use immutable event evidence instead of executing a headline as the question.
    if req.event_id and req.question.casefold().startswith("omów wiadomość:"):
        req = req.model_copy(update={"question": "Omów wiadomość: wybrane wydarzenie.", "previous": []})
    requested = resolve_assets(req.question, req.previous, available)
    preplan = route(req.question,req.previous,available,facts,event_id=req.event_id)
    personal = bool(req.simulation or req.holding or preplan.get("mode") in ("PORTFOLIO_ANALYSIS","INVESTMENT_SIMULATION"))
    if req.event_id and preplan.get("mode")=="ASSET_INVESTMENT_ANALYSIS" and not personal:
        req=req.model_copy(update={"event_id":None,"event_revision":None})
    # Public requests neither fetch private positions' quotes nor expose holdings
    # to the synthesis. An explicit simulation retains its original scope.
    if not personal:
        facts={}
        items=[]

    # Preserve the 50-position valuation even when asking about another instrument.
    simulation_ids = [req.simulation.asset_id] if req.simulation else []
    ids = list(dict.fromkeys(x for x in [* (req.visible_positions if personal else {}), *simulation_ids, *requested[:5]] if x in available))
    quotes = {}
    if ids:
        rows = {}
        for start in range(0, len(ids), 50):
            rows.update((await dashboard_quotes(",".join(ids[start:start+50])))["quotes"])
        for key, raw in rows.items():
            price = raw.get("price_usd")
            if type(price) not in (int, float) or not np.isfinite(price) or price <= 0:
                raw = dict(raw, status="missing", price_usd=None)
            quotes[key] = raw
        facts["notowania"] = {k: {f: row.get(f) for f in ("price_usd", "source", "observed_at", "status")} for k, row in quotes.items()}
        targets = [x for x in requested if x in quotes]
        if not req.simulation and not req.event_id and len(targets)==1 and preplan["calls"]==[{"tool":"quotes","assets":targets}]:
            ticker = targets[0]
            row = quotes[ticker]
            price = row.get("price_usd")
            if price is None:
                answer = f"Brak potwierdzonego notowania {ticker}. Dostawca nie zwrócił ceny."
            else:
                label = "Ostatnie dostępne notowanie" if row.get("status") != "success" else "Cena rynkowa"
                answer = f"{label} {ticker}: ${price:,.2f} USD.\nŹródło: {row.get('source') or 'nieznane'}.\nCzas notowania: {row.get('observed_at') or 'nieznany'}."
            return dict(answer=answer, sources={"notowania": {ticker: facts["notowania"][ticker]}}, status="missing" if price is None else "verified_data" if row.get("status") == "success" else "stale", tools={})
    if visible and personal:
        facts["portfel_interfejsu"] = visible_valuation(req.visible_positions, quotes)
        weights = facts["portfel_interfejsu"]["weights"]
        if not weights:
            facts["portfolio_quality"] = "insufficient_evidence" if req.visible_positions else "empty"
        else:
            items = await asyncio.to_thread(live_context.personalized_items, weights, market_scope_registry(available, req.visible_positions),req.visible_positions)

    def analysis_weights():
        if not personal:
            return {}
        if visible:
            return facts["portfel_interfejsu"]["weights"]
        return p["weights"] if p["status"] == "success" else {}

    async def collect_history(target):
        try:
            source, symbol = live_features.mapping(available[target])
            today = datetime.now(UTC).date()
            record, stale = await live_features.history(source, symbol, today)
            points = [{"at": day + "T00:00:00Z", "price": bar["price"]}
                      for day, bar in sorted(record["bars"].items())
                      if day >= (today - timedelta(days=365)).isoformat()]
            prices = [v["price"] for v in points]
            if len(prices) < 2 or not all(type(v) in (float, int) and np.isfinite(v) and v > 0 for v in prices):
                return target, {"status": "missing"}
            peak = prices[0]
            drawdown = 0.0
            for price in prices:
                peak = max(peak, price)
                drawdown = min(drawdown, price/peak-1)
            return target, dict(source=source, stale=stale, method="adjusted_close" if source == "EODHD" else "daily_price_usd", first=points[0], last=points[-1], observations=len(points), return_fraction=prices[-1]/prices[0]-1, max_drawdown=drawdown)
        except (HTTPException, ValueError, KeyError, TypeError):
            return target, {"status": "missing"}
    tools = {}
    if req.holding:
        if req.holding not in analysis_weights():
            raise HTTPException(409, "Holding unavailable")
        facts["pozycja"] = dict(asset=req.holding, weight=analysis_weights()[req.holding])
    if req.event_id:
        detail = await live_context.explain(
            req.event_id, analysis_weights(), market_scope_registry(available, req.visible_positions if personal else requested) if visible else registry, "context"
        )
        ctx = detail["context"]
        event = ctx["event"]
        if req.event_revision and req.event_revision != event.get("revision"):
            raise HTTPException(409,"Event revision changed; reopen article")
        event=await live_context.news_events.official_event_excerpt(event)
        facts["zdarzenie"] = {
            k: event.get(k) for k in ("id","revision","title", "source", "published","article_evidence","content_status", "excerpt","official_excerpt_receipt", "scenarios", "analysis_status") + (("exposure","lookthrough_exposure","impact_v2","capital") if personal else ())
        }
        facts["zdarzenie"]["conditional_channel"] = (event.get("impact_v2") or {}).get("transmission")
        if personal and ctx.get("market_sensitivity", {}).get("status") == "estimated":
            facts["historyczna_beta"] = {k: ctx["market_sensitivity"][k] for k in
                ("version", "benchmark", "observations", "through", "portfolio", "limitations", "source")}
        if event.get("semantic"):
            facts["hipotezy_zdarzenia"] = dict(status="unverified_semantics", claims=event["semantic"]["claims"][:3],
                                               warning="Unverified public-source hypotheses, not facts, signals or predictions")
        if ctx.get("sector_mechanisms"):
            facts["mechanizmy_sektorowe"]=[{k:r[k] for k in ("id","sector","description","condition","countercase","source","validation_status")} for r in ctx["sector_mechanisms"][:3]]
        if ctx.get("portfolio_risk", {}).get("status") == "success":
            facts["ryzyko_powiazanych_pozycji"] = {k:ctx["portfolio_risk"].get(k) for k in ("as_of", "observations", "volatility", "affected_contributions", "affected_risk_share", "method")}
        facts["analogie"] = {
            k: {h: {field: row.get(field) for field in ("count", "benchmark", "median")}
                for h, row in horizons.items()}
            for k, horizons in list(ctx["historical_data"].items())[:8]
        }
        tools["event"] = dict(
            impact_v2=event.get("impact_v2"),presentation=ctx.get("presentation"),sector_mechanisms=ctx.get("sector_mechanisms",[]),
            historical_data=ctx["historical_data"], title=event["title"],
            semantic=event.get("semantic"), evidence_ids=ctx.get("evidence_ids", []),
            sensitivity=ctx.get("sensitivity", []), risk=ctx.get("portfolio_risk"),
            summary=detail["local_summary"], scenarios=event.get("scenarios", [])[:2],
        )
    if req.simulation:
        result = await simulate_visible(req.simulation, available, facts["portfel_interfejsu"], quotes) if visible else await simulate(req.simulation, book)
        tools["simulation"] = result
        facts["symulacja"] = dict(
            **req.simulation.model_dump(), status=result["status"],
            as_of=result.get("as_of"), observations=result.get("observations"),
            reason=result.get("reason"), basis=result.get("basis", "ledger_weights"),
            sources=result.get("sources"),
        )
        if result["status"] == "success":
            for phase, data in (("before", result), ("after", result["after"])):
                facts["symulacja"][phase] = {
                    k: data["metrics"].get(k)
                    for k in ("diversification_score", "capital_hhi", "volatility", "drawdown")
                }
    if tools and not visible and (await dashboard(book))["revision"] != req.revision:
        raise HTTPException(409, "Portfolio changed")
    allowed = set(ids) | set(requested) | set(analysis_weights())
    # One verified sample per chat request for same-scope research,
    # optimization and projection. Not a cross-user or cross-snapshot cache.
    panel_lock=asyncio.Lock()
    shared_panel=None
    async def request_panel():
        nonlocal shared_panel
        async with panel_lock:
            if shared_panel is None:
                shared_panel=await historical_panel(analysis_weights(),available)
            return shared_panel
    async def dispatch_tool(name, assets):
        chosen = list(assets)
        if not personal and name in portfolio_chat.chat_router._BOOK | {"investment_simulation"}:
            return {"status":"invalid","reason":"portfolio_not_requested"}
        if name == "calendar":
            if requested and re.search(r"raport|wynik|earnings",req.question,re.I):
                return await financial_analysis.earnings_calendar({k:available[k] for k in requested[:5] if k in available})
            if re.search(r"\b(?:fed|fomc)\b",req.question,re.I):
                value=await asyncio.to_thread(economic_calendar.fomc_upcoming)
                if value["status"]!="success":
                    await economic_calendar.refresh_fomc()
                    value=await asyncio.to_thread(economic_calendar.fomc_upcoming)
                return value
            value=await asyncio.to_thread(economic_calendar.upcoming)
            if value["status"]!="success":
                await economic_calendar.refresh()
                value=await asyncio.to_thread(economic_calendar.upcoming)
            # Exact title supplied by the UI; do not replace unavailable event
            # with an unrelated calendar item.
            if req.question.startswith("Omów nadchodzące wydarzenie BLS:"):
                title=req.question.split(":",1)[1].strip()
                value["items"]=[row for row in value["items"] if row["title"].casefold()==title.casefold()]
            elif re.search(r"\b(?:fed|fomc|ecb|ebc|nbp|earnings|nvidia|nvda|aapl|apple|microsoft)\b",req.question,re.I):
                value.update(status="insufficient_evidence",items=[],reason="requested_calendar_outside_bls_coverage")
            elif re.search(r"\b(?:cpi|inflac\w*)\b",req.question,re.I):
                value["items"]=[row for row in value["items"] if re.search(r"Consumer Price Index",row["title"],re.I)]
            return value
        if name == "quotes" and chosen:
            return {"quotes":{k:quotes[k] for k in chosen if k in quotes}} if all(k in quotes for k in chosen) else await dashboard_quotes(",".join(chosen))
        if name == "history" and chosen:
            return dict(await asyncio.gather(*(collect_history(k) for k in chosen)))
        if name == "fundamentals" and chosen:
            rows = await asyncio.gather(*(live_profiles.profile(available[k]) for k in chosen))
            result={k: {**{field: row.get(field) for field in ("status", "source", "metrics", "observed_at", "available_at", "registry", "missing","method","asset_id")},
                        "annual_comparison": portfolio_chat.chat_evidence.fundamental_trends(row),
                        "financial_history":(row.get("history") or [])[-2:-1],
                        "quarterly":(row.get("quarterly") or [])[-2:],
                        "ttm":row.get("ttm"),
                        "accounting_valuation":financial_analysis.valuation(row,quotes.get(k,{})),
                        "annual_valuation_context":live_profiles.price_to_reported_earnings(row,quotes.get(k,{}))} for k,row in zip(chosen,rows)}
            if "valuation" in preplan.get("intents",[]):
                caps=await asyncio.gather(*(financial_analysis.market_cap_context(available[k],row) for k,row in zip(chosen,rows)))
                for k,cap in zip(chosen,caps):result[k]["market_cap_context"]=cap
            if len(chosen)>1:
                result["peer_comparison"]=financial_analysis.compare(dict(zip(chosen,rows)))
            return result
        if name == "portfolio_risk":
            weights = analysis_weights()
            if not weights or len(weights)>50 or not set(weights)<=set(available):
                return {"status": "insufficient_evidence"}
            result = await live_features.analyze(weights, available)
            return {**{k: result.get(k) for k in ("status", "assets", "metrics", "as_of", "observations", "methodology", "sources", "missing", "sensitivity", "replay", "quality", "individual", "sentiment_groups", "input_id", "computed_at", "start", "annualization")},
                    "snapshot_id":facts.get("portfel_interfejsu",{}).get("snapshot_id") if visible else p["revision"],
                    "weight_basis":"invested_instruments_only", "cash_usd":None if visible else p.get("cash_usd")}
        if name == "macro":
            panel = await asyncio.to_thread(regimes.panel, False)
            priority = ("DFF", "CPIAUCSL", "DGS10", "DGS2", "UNRATE", "VIXCLS", "NFCI", "BAMLH0A0HYM2", "DFII10", "DTWEXBGS")
            missing = [code for code in priority if panel["series"][code]["status"] != "success"]
            sem = asyncio.Semaphore(3)
            async def refresh_one(code):
                try:
                    async with sem, asyncio.timeout(7):
                        await regimes.update(code)
                except (TimeoutError, ValueError, live_features.providers.IntegrationUnavailable):
                    pass
            try:
                async with asyncio.timeout(19):
                    await asyncio.gather(*(refresh_one(code) for code in missing))
            except TimeoutError:
                pass
            panel = await asyncio.to_thread(regimes.panel, False)
            return {**{k: panel[k] for k in ("status", "as_of", "coverage", "curve_10y_2y_pp", "cpi_yoy_fraction", "vintage")},
                    "series": {code: {k: row.get(k) for k in ("status", "value", "unit", "observed", "source", "available_at")} for code, row in panel["series"].items()}}
        if name == "asset_intelligence" and chosen:
            return await asyncio.to_thread(factory.context, chosen, datetime.now(UTC))
        if name == "relationships" and chosen:
            return {k: await asyncio.to_thread(knowledge.dna, k) for k in chosen}
        if name == "asset_lookthrough" and chosen:
            public_registry=await asyncio.to_thread(knowledge.registry)
            result={}
            for k in chosen:
                if public_registry.get(k,{}).get("kind")!="etf":
                    result[k]={"status":"insufficient_evidence","reason":"verified_fund_listing_required"};continue
                try:
                    values=await asyncio.to_thread(knowledge.lookthrough,knowledge.Basket(weights={k:1.0}))
                    result[k]=dict(values,status="partial" if values.get("partial") else "success",asset_id=k,source="Knowledge Center dated compositions",scope="public_fund_only")
                except (ValueError,TypeError,KeyError,HTTPException):
                    result[k]={"status":"insufficient_evidence","reason":"validated_composition_missing"}
            return result
        if name in ("benchmark", "lookthrough"):
            weights = analysis_weights()
            if not weights:
                return {"status": "insufficient_evidence"}
            if name == "benchmark":
                result = await comparisons.compare(weights, available, "SPY")
                result = result.model_dump(mode="json") if isinstance(result, BaseModel) else result
            else:
                result = await asyncio.to_thread(knowledge.lookthrough, knowledge.Basket(weights=weights))
            return result
        if name == "research":
            return await asyncio.to_thread(findings.retrieve, datetime.now(UTC), chosen or list(analysis_weights()), limit=10)
        if name == "event_research":
            weights = analysis_weights()
            selected = [row for row in items if row.get("uid") or row.get("id")][:3]
            results = []
            for row in selected:
                try:
                    ctx = await asyncio.to_thread(live_context._context, row.get("uid") or row.get("id"), weights, market_scope_registry(available, req.visible_positions if personal else requested) if visible else registry)
                    result={k: ctx.get(k) for k in ("event", "historical_data", "observed_reactions", "findings", "scenario_context", "limitations")}
                    if not personal:
                        result["event"]={k:row.get(k) for k in ("id","revision","title","source","published","excerpt","article_evidence","official_excerpt_receipt")}
                    results.append(result)
                except (HTTPException, ValueError, KeyError, TypeError):
                    continue
            return results or {"status": "insufficient_evidence"}
        if name == "research_validation":
            selected = set(chosen or analysis_weights())
            rows = await asyncio.to_thread(research_lab.load_events)
            groups = {}
            for row in rows:
                if row.asset in selected and row.outcome < datetime.now(UTC):
                    groups.setdefault((row.asset, row.category, row.benchmark, row.currency, row.horizon), []).append(row)
            reports = []
            for key, group in sorted(groups.items(), key=lambda item: -len(item[1]))[:5]:
                if len(group) >= 10:
                    report = await asyncio.to_thread(research_lab.evaluate, group, 20)
                    reports.append(dict(asset=key[0], category=key[1], benchmark=key[2], currency=key[3], horizon=key[4], validation={k:v for k,v in report.items() if k != "trace"}))
            return reports or {"status": "insufficient_evidence"}
        if name in ("risk_model_validation","allocation_validation","monte_carlo_validation"):
            weights=analysis_weights()
            panel=await request_panel()
            if panel["status"]!="success":
                return panel
            args=([weights[k] for k in panel["assets"]],panel["returns"])
            fn={"risk_model_validation":quant_validation.risk_backtest,
                "allocation_validation":quant_validation.optimization_backtest,
                "monte_carlo_validation":quant_validation.simulation_backtest}[name]
            kwargs={"annualization":365 if all(available[k].get("kind")=="crypto" for k in weights) else 252} if name=="allocation_validation" else {}
            report=await asyncio.to_thread(fn,*args,**kwargs)
            return dict({k:v for k,v in report.items() if k not in ("records","windows")},
                        evaluated_observations=len(report.get("records",[])),evaluated_windows=len(report.get("windows",[])),
                        panel_receipt=panel["panel_receipt"], as_of=panel["dates"][-1], sources=panel["sources"],
                        snapshot_id=facts.get("portfel_interfejsu",{}).get("snapshot_id") if visible else p["revision"],
                        weight_basis="invested_instruments_only")
        if name == "optimization":
            return await optimize_weights(analysis_weights(), available,panel=await request_panel())
        if name == "investment_simulation":
            if "simulation" in tools:
                return tools["simulation"]
            return {"status":"requires_parameters", "required":"asset_id, amount_usd, funding"}
        if name == "future":
            total = facts.get("portfel_interfejsu", {}).get("total_usd") if visible else p.get("total_usd")
            if visible:
                return await project_weights(analysis_weights(), total, available,panel=await request_panel())
            if p.get("cash_usd") is None:
                return {"status":"insufficient_evidence","reason":"account_cash_not_verified"}
            return await project_weights(analysis_weights(), total, available, cash_usd=p["cash_usd"],cash_known=True,panel=await request_panel())
        if name == "stress":
            return {k: await historical_stress(k) for k in chosen if k in registry}
        if name == "news":
            weights = analysis_weights()
            if not personal:
                public_registry=market_scope_registry(available,requested)
                items[:] = await asyncio.to_thread(live_context.public_event_items, public_registry,
                                                   assets=requested, question=req.question)
                # Only existing authorized adapters. Refresh missing public evidence,
                # never send a query or the private portfolio to an external news model.
                if not items:
                    try:
                        async with asyncio.timeout(12):
                            if preplan.get("mode")=="EVENT_ANALYSIS" and re.search(r"ecb|ebc|lagarde|monetary policy statement",req.question,re.I):
                                rows=await live_context.providers.ecb()
                                await asyncio.to_thread(live_context.archive_articles,rows,True,"ecb")
                            elif requested:
                                # Identity and venue resolution were checked before the query.
                                tickers=sorted({str(public_registry[k].get("ticker","")).upper() for k in requested[:5] if k in public_registry})
                                if tickers:
                                    payload=await live_context.providers.asset_news(tickers)
                                    if isinstance(payload,dict) and isinstance(payload.get("data"),list):
                                        await asyncio.to_thread(live_context.archive_articles,payload["data"][:10],False,"Marketaux")
                            else:
                                await live_context.headlines({},public_registry)
                        items[:] = await asyncio.to_thread(live_context.public_event_items,public_registry,assets=requested,question=req.question)
                    except (TimeoutError,HTTPException,ValueError,KeyError,live_features.providers.IntegrationUnavailable):
                        pass
                if preplan.get("mode")=="EVENT_ANALYSIS" and len(items)==1:
                    items[0]=await live_context.news_events.official_event_excerpt(items[0])
                    facts["zdarzenie"]={k:items[0].get(k) for k in ("id","revision","title","source","published","excerpt","content_status")}
                return [{k: row.get(k) for k in ("title","source","published","id","revision","excerpt","article_evidence","symbols","content_status","official_excerpt_receipt")} for row in items] or {"status":"insufficient_evidence","reason":"no_matching_public_news"}
            if not weights:
                return {"status": "insufficient_evidence", "reason": "no_portfolio_weights"}
            try:
                async with asyncio.timeout(18):
                    fresh = await live_context.headlines(weights, market_scope_registry(available, req.visible_positions) if visible else available)
                if fresh.get("items"):
                    items[:] = await asyncio.to_thread(live_context.personalized_items,weights,market_scope_registry(available,req.visible_positions) if visible else available,req.visible_positions if visible else weights)
            except (TimeoutError, HTTPException, ValueError, KeyError, live_features.providers.IntegrationUnavailable):
                pass
            return [{k: row.get(k) for k in ("title", "source", "published", "symbols", "url", "uid", "id")} for row in items[:8]] or {"status": "insufficient_evidence", "reason": "no_headlines"}
        return {"status": "unsupported_or_missing_assets"}
    async def run_tool(name, assets):
        rejection = portfolio_chat.chat_router.validate_call(name, assets, allowed & set(available))
        if rejection:
            return {"status":"invalid","reason":rejection}
        row = await dispatch_tool(name, assets)
        if isinstance(row,dict) and name in {"portfolio_risk","optimization","future","benchmark","lookthrough",
                 "risk_model_validation","allocation_validation","monte_carlo_validation"}:
            if visible and name in {"portfolio_risk","optimization","future"}:
                return analysis_contract.attach(row, facts.get("portfel_interfejsu",{}).get("snapshot_id"), name,
                    extra={"min_weight":0.0,"max_weight":1.0,"max_turnover":None,"cost_bps":None} if name=="optimization" else None)
            row.setdefault("snapshot_id",facts.get("portfel_interfejsu",{}).get("snapshot_id") if visible else p["revision"])
            row.setdefault("weight_basis","invested_instruments_only")
        return row
    reply = await portfolio_chat.answer(req, facts, run_tool, portfolio_chat.chat_router.AssetScope({k:available[k] for k in allowed & set(available)}))
    if not visible and (await asyncio.wait_for(dashboard(book), timeout=15))["revision"] != req.revision:
        raise HTTPException(409, "Portfolio changed")
    return dict(reply, tools=tools, snapshot_id=facts.get("portfel_interfejsu",{}).get("snapshot_id") if visible else p["revision"],
                snapshot_basis="visible_positions_and_quotes" if visible else "ledger_revision")


@router.post("/news")
async def news(book: Book = "main"):
    p = await dashboard(book)
    weights = p["weights"] if p["status"] == "success" else {}
    registry = market.registry()
    context_weights = news_weights(weights, registry, not p["holdings"])
    result = await live_context.headlines(context_weights, registry)
    if context_weights and not weights:
        result["basis"] = "sample_weights"
    if weights:
        if notify(book, result["items"]):
            await push.dispatch(book, retry=True)
    return result


@router.post("/explain")
async def explain(req: Explanation, book: Book = "main"):
    if req.mode == "claude" and not req.consent:
        raise HTTPException(403, "Explicit cloud consent required")
    p = await dashboard(book)
    return await live_context.explain(
        req.uid,
        p["weights"] if p["status"] == "success" else {},
        market.registry(),
        req.mode,
    )


@router.get("/alerts")
def alerts(book: Book = "main"):
    return dict(
        rules=preferences(book),
        items=store.records("live_alerts:" + book, limit=100),
        schedule=store.get_record("live_schedule", book),
    )


@router.post("/alerts")
def rules(data: Rules, book: Book = "main"):
    store.archive("live_rules", {book: data.model_dump()})
    return alerts(book)


@router.post("/alerts/{uid}/read")
def read(uid: str, book: Book = "main"):
    row = store.get_record("live_alerts:" + book, uid)
    if not row:
        raise HTTPException(404)
    store.archive("live_alerts:" + book, {uid: dict(row, read=True)})
    return alerts(book)


@router.get("/fx")
async def historical_fx(
    currency: Annotated[str, Query(pattern="^[A-Z]{3}$")], at: datetime
):
    """Offer the previous USD conversion close, never a future or same-day rate."""
    if not at.tzinfo or at > market.now() or at.year < 1970 or currency == "USD":
        raise HTTPException(422, "Expected a dated non-USD execution")
    day = at.astimezone(UTC).date()
    symbol = currency + "USD.FOREX"
    uid = f"{symbol}:{day}"
    cached = store.get_record("live_fx", uid)
    if cached:
        return cached
    start, end = day - timedelta(days=5), day - timedelta(days=1)
    try:
        payload = await market.providers.fetch(
            "https://eodhd.com/api/eod/" + symbol,
            {
                "api_token": market.providers.config("EODHD_API_KEY"),
                "from": str(start),
                "to": str(end),
                "fmt": "json",
            },
        )
        rates = {}
        for bar in payload:
            session = date.fromisoformat(bar["date"])
            if start <= session <= end:
                rate = round(market.positive(bar["close"]), 12)
                if not rate or rates.setdefault(session, rate) != rate:
                    raise ValueError()
        if not rates:
            return dict(status="insufficient_evidence")
        latest = max(rates)
        result = dict(
            status="success",
            currency=currency,
            source="EODHD",
            symbol=symbol,
            session=str(latest),
            fx_usd=rates[latest],
            retrieved_at=market.now().isoformat(),
        )
        store.archive("live_fx", {uid: result})
        return result
    except market.IntegrationUnavailable as exc:
        return dict(
            status="rate_limited" if "429" in str(exc) else "provider_unavailable"
        )
    except (KeyError, ValueError, TypeError, OverflowError):
        return dict(status="invalid_response")


@router.get("/usage")
def counters():
    result = usage.overview([*transport.HOSTS.values(), "Claude"])
    result["providers"]["Claude"]["cost"] = spending.report()
    return result


@router.get("/stress")
async def historical_stress(asset_id: str):
    from stress_context import build_stress_context

    asset = listing(asset_id)
    today = market.now().date()
    try:
        source, symbol = live_features.mapping(asset)
        record, fallback = await live_features.history(
            source, symbol, today, 1095 if source == "EODHD" else 365
        )
        bars = live_features.history_series(record,source,symbol,today)
        dates = sorted(bars)
        crypto = source == "CoinGecko"
        if any(
            (date.fromisoformat(b) - date.fromisoformat(a)).days > (1 if crypto else 5)
            for a, b in zip(dates, dates[1:])
        ):
            return dict(status="insufficient_evidence", reason="calendar_gap")
        stale = fallback or (today - date.fromisoformat(dates[-1])).days > (
            2 if crypto else 5
        )
        rows = [dict(date=d, adjusted_close=bars[d]) for d in dates]
        context = await asyncio.to_thread(build_stress_context, asset_id, rows)
        return dict(
            context,
            currency="USD",
            source=source,
            source_symbol=symbol,
            status="stale"
            if stale
            else "success"
            if context["price_stress"]["score"] is not None
            else "insufficient_evidence",
        )
    except transport.IntegrationUnavailable as exc:
        return dict(
            status="rate_limited" if "429" in str(exc) else "provider_unavailable"
        )
    except (ValueError, KeyError, TypeError, IndexError, ArithmeticError):
        return dict(status="insufficient_evidence")


class MacroSeries(BaseModel):
    series: str
    status: Literal["success", "missing", "stale"]
    source: str
    unit: str | None = None
    observed: date | None = None
    available_at: datetime | None = None
    input_id: str | None = None
    sample: int | None = None
    value: float | None = None
    values: dict[str, float] | None = None


class MacroPanel(BaseModel):
    status: Literal["success", "partial", "insufficient_evidence"]
    as_of: datetime
    coverage: float
    vintage: str
    series: dict[str, MacroSeries]
    curve_10y_2y_pp: float | None
    cpi_yoy_fraction: float | None


@router.get("/macro", response_model=MacroPanel, response_model_exclude_none=True)
def macro(history: bool = False):
    return regimes.panel(history)


@router.post("/macro", response_model=MacroPanel, response_model_exclude_none=True)
async def refresh_macro():
    return await regimes.refresh()


@router.get("/snapshots")
def snapshots(limit: int = Query(default=10, ge=1, le=50)):
    return dict(
        version=1,
        scope="shared_private_workspace",
        items=store.records("financial_snapshot_v1", limit=limit),
    )


@router.get("/jobs")
def job_history():
    return dict(
        schedule=store.get_record("live_schedule", "main"),
        items=store.records(nightly.JOBS, limit=100),
    )


@router.get("/benchmark", response_model=comparisons.Result)
async def compare_market(
    benchmark: Literal["SPY", "BTC", "ETH"],
    book: Book = "main",
    asset_id: str | None = None,
):
    if asset_id:
        listing(asset_id)
        weights = {asset_id: 1.0}
    else:
        weights = (await current(book))["weights"]
    return await comparisons.compare(
        weights, await asyncio.to_thread(market.registry), benchmark
    )


@router.post("/listing-events")
def record_event(event: listings.Event):
    return listings.register(event, market.registry())


@router.get("/listing-events")
def listing_events(asset_id: str):
    asset = listing(asset_id)
    return dict(
        asset_id=asset_id,
        activity=asset.get("activity", "unknown"),
        ticker=asset["ticker"],
        events=asset.get("listing_history", []),
    )


@router.post("/history")
async def historical_nav(book: Book = "main"):
    import live_nav

    return await live_nav.build(ledger.trades(book), market.registry())


@router.post("/actions")
async def corporate_actions(asset_id: str):
    import actions

    return await actions.refresh(asset_id, listing(asset_id))


@router.get("/journal")
def journal(book: Book = "main", limit: int = Query(default=50, ge=1, le=250)):
    return ledger.audit(book, limit)
