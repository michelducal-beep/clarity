"""Private, explicitly enabled feed collection and constrained extraction."""

import asyncio
import hashlib
import json
import os
import re
import time
from contextlib import asynccontextmanager
from contextvars import ContextVar
from datetime import datetime
from email.utils import parsedate_to_datetime
from xml.etree.ElementTree import ParseError

from cachetools import TTLCache
from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

import providers
import store
from pipeline import assets, feed, mentions, utc
from providers import IntegrationUnavailable, local_ai

retrieval = ContextVar("retrieval", default=())
PROMPT = "extract-2"
outputs = TTLCache(maxsize=256, ttl=3600)
queue = asyncio.Lock()
monitor = {}


class Article(BaseModel):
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


def context_for(text):
    symbols = set(mentions(text))
    selected = []
    for kind in ("edges", "outcomes"):
        for row in store.records(kind, limit=250):
            if row.get("verified") and symbols.intersection(
                (row.get("asset"), row.get("source"), row.get("target"))
            ):
                selected.append(
                    json.dumps(
                        {
                            k: row[k]
                            for k in (
                                "asset",
                                "source",
                                "target",
                                "relationship",
                                "type",
                                "observed_at",
                                "evidence",
                            )
                            if k in row
                        },
                        ensure_ascii=False,
                    )[:350]
                )
                if len(selected) >= 4:
                    return selected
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
                monitor[source] = {"checked": utc(), "items": len(items)}
            except Exception:
                monitor[source] = {"checked": utc(), "error": "unavailable"}
        await asyncio.sleep(minutes * 60)


@asynccontextmanager
async def lifespan(app):
    try:
        minutes = int(os.getenv("NEWS_INTERVAL_MINUTES", "0"))
    except ValueError:
        minutes = 0
    task = asyncio.create_task(scheduled(minutes)) if minutes >= 15 else None
    try:
        yield
    finally:
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


router = APIRouter(lifespan=lifespan)


@router.get("/news/schedule")
def schedule():
    return monitor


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
    key = hashlib.sha256(
        (PROMPT + os.getenv("OLLAMA_MODEL", "") + "\0" + text).encode()
    ).digest()
    started = time.perf_counter()
    try:
        async with asyncio.timeout(120):
            async with queue:
                if key in outputs:
                    return dict(outputs[key], cached=True)
                token = retrieval.set(context_for(text))
                try:
                    for attempt in range(2):
                        try:
                            result = checked(await local_ai(text), text)
                            response = dict(
                                status="unverified_extraction",
                                result=result,
                                prompt=PROMPT,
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
