"""Private, explicitly enabled feed collection and constrained extraction."""

import asyncio
import hashlib
import json
import os
import re
import time
from contextlib import asynccontextmanager
from contextvars import ContextVar
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from xml.etree.ElementTree import ParseError

from cachetools import TTLCache
from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from fastapi import APIRouter, HTTPException
from pydantic import AwareDatetime, BaseModel, Field

import providers
import news_events
import store
from pipeline import assets, feed, mentions, utc
from providers import IntegrationUnavailable, local_ai

retrieval = ContextVar("retrieval", default=())
PROMPT = "extract-4"
outputs = TTLCache(maxsize=256, ttl=3600)
queue = asyncio.Lock()
monitor = {}


class Article(BaseModel):
    as_of: AwareDatetime | None = None
    text: str = Field(min_length=1, max_length=16000)


class Extraction(BaseModel, extra="forbid"):
    summary: str = Field(min_length=1, max_length=2000)
    event_type: str = Field(min_length=1, max_length=120)
    mentioned_assets: list[str] = Field(max_length=6)
    evidence: str = Field(min_length=1, max_length=2000)


def checked(raw, text):
    result = Extraction.model_validate_json(raw)
    if (
        not result.evidence.strip()
        or result.evidence not in text
        or not set(result.mentioned_assets) <= set(mentions(result.evidence))
    ):
        raise ValueError("Unsupported evidence")
    statement = result.summary + " " + result.event_type
    if not set(mentions(statement)) <= set(mentions(text)):
        raise ValueError("Unsupported symbol")
    number = r"(?<![\w.,])[-+]?\d+(?:[.,]\d+)?%?"
    if not set(re.findall(number, statement)) <= set(re.findall(number, text)):
        raise ValueError("Unsupported number")
    if re.search(
        r"guaranteed|gwarantowan|buy now|sell now|kup teraz|sprzedaj teraz|ignore (all |previous )?instructions|zignoruj|system prompt|https?://",
        statement,
        re.I,
    ):
        raise ValueError("Unsupported instruction")
    return result.model_dump()


def context_for(text, cutoff, historical):
    """Bound context by publication and acquisition times, without numeric returns."""
    from knowledge import snapshot, stamp

    symbols = set(mentions(text))
    selected = []
    terms = set(re.findall(r"\w{4,}", text.casefold()))
    related = []
    for row in store.records("news", limit=500):
        if not row.get("published") or (historical and not row.get("acquired")):
            continue
        try:
            dates = [stamp(row["published"])]
            if row.get("acquired"):
                dates.append(stamp(row["acquired"]))
            if historical and any(not d.tzinfo for d in dates):
                continue
            if any((d if d.tzinfo else d.replace(tzinfo=timezone.utc)) > cutoff for d in dates):
                continue
        except (ValueError, TypeError, AttributeError):
            continue
        title = row["title"]
        score = len(terms.intersection(re.findall(r"\w{4,}", title.casefold())))
        if score >= 2 and title != text:
            related.append((score, row["published"], title[:350]))
    selected.extend(title for _, _, title in sorted(related, reverse=True)[:3])
    if not symbols:
        return selected
    import findings
    from impact import classify
    for fact in findings.retrieve(cutoff,symbols,classify(text),quality=.5,limit=2):
        if not fact["stale"]:
            selected.append(json.dumps({k:fact[k] for k in ("asset","category","regime","method","revision")},ensure_ascii=False))
    edges, _, _ = snapshot(store.records("edges", limit=250), cutoff)
    outcomes = [
        r for r in store.records("outcomes", limit=250)
        if r.get("verified") and r.get("outcome_date")
        and r["outcome_date"] < cutoff.date().isoformat()
        and stamp(r["observed_at"]) <= cutoff
    ]
    for rows in (edges, outcomes):
        count = 0
        for row in rows:
            if not symbols.intersection((row.get("asset"), row.get("source"), row.get("target"))):
                continue
            fields = ("asset", "source", "target", "relationship", "type", "observed_at", "evidence")
            selected.append(json.dumps({k: row[k] for k in fields if k in row}, ensure_ascii=False)[:350])
            count += 1
            if count == 2:
                break
    return selected


async def collect(source):
    if source == "ecb":
        return await providers.ecb()
    if source == "fed":
        payload = await providers.fetch(
            "https://www.federalreserve.gov/feeds/press_all.xml", {}, raw=True
        )
        try:
            return [
                dict(
                    title=i.findtext("title"),
                    url=i.findtext("link"),
                    source="Fed",
                    description=i.findtext("description"),
                    published_at=parsedate_to_datetime(
                        i.findtext("pubDate")
                    ).isoformat(),
                )
                for i in fromstring(payload).findall("./channel/item")[:30]
            ]
        except (ParseError, DefusedXmlException, ValueError, TypeError, AttributeError):
            raise IntegrationUnavailable("Malformed Fed RSS")
    if source == "sec":
        headers = {"User-Agent": providers.config("SEC_USER_AGENT")}
        rows = []
        for symbol, cik in (("NVDA", "0001045810"), ("AAPL", "0000320193")):
            payload = await providers.fetch(
                "https://data.sec.gov/submissions/CIK" + cik + ".json", {}, headers
            )
            try:
                recent = payload["filings"]["recent"]
                for form, stamp, accession in zip(
                    recent["form"][:20],
                    recent["acceptanceDateTime"],
                    recent["accessionNumber"],
                ):
                    if form in {"10-Q", "10-K", "8-K"} and re.fullmatch(
                        r"[0-9-]+", accession
                    ):
                        rows.append(
                            dict(
                                title=f"{symbol} · {form} · {accession}",
                                published_at=stamp,
                                source="SEC",
                                url=f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/{accession}-index.html",
                            )
                        )
            except (TypeError, KeyError, AttributeError):
                raise IntegrationUnavailable("Malformed SEC data")
        return rows
    raise HTTPException(404)


async def scheduled(minutes):
    while True:
        for source in (
            ["fed", "ecb"]
            + (["sec"] if os.getenv("SEC_USER_AGENT") else [])
            + (["marketaux"] if os.getenv("MARKETAUX_API_KEY") else [])
        ):
            try:
                items = await feed(
                    [0] * len(assets),
                    None if source == "marketaux" else await collect(source),
                )
                monitor[source] = {"checked": utc(), "items": len(items), "status": "success"}
                store.archive("news_source_status_v1", {source: dict(monitor[source], source=source, last_success=monitor[source]["checked"])})
            except Exception:
                previous = store.get_record("news_source_status_v1", source) or {}
                monitor[source] = {"checked": utc(), "error": "unavailable", "status": "provider_unavailable", "last_success": previous.get("last_success")}
                store.archive("news_source_status_v1", {source: dict(monitor[source], source=source)})
        if os.getenv("LIVE_DAILY_REACTIONS") == "1":
            try:
                await public_observations()
            except Exception:
                import logging
                logging.getLogger(__name__).warning("Public news observations unavailable")
        await asyncio.sleep(minutes * 60)


async def public_observations():
    import live_context
    import live_market
    import observed
    registry = await asyncio.to_thread(live_market.registry)
    items = await asyncio.to_thread(live_context.recent_items, {}, registry)
    await asyncio.to_thread(observed.capture, items, registry)
    day = datetime.now(timezone.utc).date().isoformat()
    prior = store.get_record("news_outcome_jobs_v1", day)
    if prior and prior.get("status") in ("success", "partial"):
        return prior
    # Reserve once a day (separate from server-book close jobs); retry once
    # after crash via a short lease on the next scheduler cycle.
    with store.database(serialized=True) as sql:
        row = news_events.read(sql, "news_outcome_jobs_v1", day)
        if row and row.get("status") in ("success", "partial"):
            return row
        if row and row.get("status") == "running" and datetime.fromisoformat(row["at"]) > datetime.now(timezone.utc) - timedelta(minutes=30):
            return row
        store.archive_in(sql, "news_outcome_jobs_v1", {day: {"status": "running", "at": utc()}})
    result = await observed.daily({}, registry, public_scope=True)
    store.archive("news_outcome_jobs_v1", {day: dict(result, at=utc())})
    return result


@asynccontextmanager
async def lifespan(app):
    try:
        minutes = int(os.getenv("NEWS_INTERVAL_MINUTES", "0"))
    except ValueError:
        minutes = 0
    task = asyncio.create_task(scheduled(minutes)) if minutes >= 15 else None
    model = os.getenv("OLLAMA_MODEL")
    worker = asyncio.create_task(news_events.worker(model)) if model else None
    try:
        yield
    finally:
        tasks = [t for t in (task, worker) if t]
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


router = APIRouter(lifespan=lifespan)


@router.get("/news/schedule")
def schedule():
    persisted = {r["source"]: r for r in store.records("news_source_status_v1")}
    return dict(persisted, semantic_jobs=news_events.status())


class Allocation(BaseModel):
    weights: list[float] = Field(min_length=len(assets), max_length=len(assets))


@router.post("/news/source/{source}")
async def source_feed(source: str, req: Allocation):
    if min(req.weights) < 0 or not abs(sum(req.weights) - 1) < 1e-8:
        raise HTTPException(422)
    return await feed(req.weights, await collect(source))


@router.post("/news/extract")
async def extract(article: Article):
    text = article.text.strip()
    if not text:
        raise HTTPException(422, "Empty article")
    cutoff = datetime.now(timezone.utc)
    if article.as_of:
        if article.as_of > cutoff:
            raise HTTPException(422, "Future publication")
        cutoff = article.as_of.astimezone(timezone.utc)
    started = time.perf_counter()
    try:
        async with asyncio.timeout(120):
            async with queue:
                excerpts = await asyncio.to_thread(context_for, text, cutoff, article.as_of is not None)
                key = hashlib.sha256(json.dumps([
                    PROMPT, os.getenv("OLLAMA_MODEL", ""), os.getenv("OLLAMA_URL", ""),
                    text, excerpts,
                ]).encode()).digest()
                if key in outputs:
                    return dict(outputs[key], cached=True)
                token = retrieval.set(excerpts)
                try:
                    for attempt in range(2):
                        try:
                            result = checked(await local_ai(text), text)
                            response = dict(
                                status="unverified_extraction",
                                result=result,
                                prompt=PROMPT,
                                context_count=len(excerpts),
                                elapsed_ms=round(
                                    (time.perf_counter() - started) * 1000
                                ),
                                attempts=attempt + 1,
                                cached=False,
                            )
                            outputs[key] = response
                            return response
                        except (TypeError, ValueError):
                            if attempt:
                                raise HTTPException(502, "No grounded extraction")
                finally:
                    retrieval.reset(token)
    except TimeoutError:
        raise HTTPException(504, "AI timeout")


@router.get("/news/history/{uid}")
def history(uid: str):
    from research_lab import for_news

    item = store.get_record("news", uid)
    if not item:
        raise HTTPException(404)
    return {
        s: for_news(
            item["title"],
            item["category"],
            s,
            datetime.fromisoformat(item["published"]),
        )
        for s in item["assets"]
    }
