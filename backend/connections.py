"""Private operator probes, with provider-specific payload checks."""

import asyncio
import math
import os
from datetime import date, timedelta

import httpx
from fastapi import APIRouter, HTTPException

import providers as p
from transport import events, record, stamp

router = APIRouter(prefix="/integrations")
fields = {
    "EODHD": "EODHD_API_KEY",
    "Twelve Data": "TWELVE_DATA_API_KEY",
    "CoinGecko": "COINGECKO_API_KEY",
    "Marketaux": "MARKETAUX_API_KEY",
    "SEC": "SEC_USER_AGENT",
    "Ollama": "OLLAMA_MODEL",
    "Claude": "ANTHROPIC_API_KEY",
    "FRED": "",
    "Fed": "",
    "ECB": "",
    "GLEIF": "",
    "OpenFIGI": "",
    "State Street": "",
}
lock = asyncio.Lock()


def configured(name):
    return not fields[name] or bool(os.getenv(fields[name], "").strip())


def status(name):
    return dict(
        name=name,
        variable=fields[name],
        configured=configured(name),
        **events.get(name, {}),
    )


@router.get("")
def providers():
    return [status(name) for name in fields]


async def validate(name):
    if name == "EODHD":
        end = date.today() - timedelta(days=1)
        rows = await p.eod_history("AAPL.US", str(end - timedelta(days=10)), str(end))
        row = max(rows, key=lambda x: x["date"])
        if not 0 < float(row["adjusted_close"]) < 1e15:
            raise ValueError()
        return date.fromisoformat(row["date"]).isoformat()
    if name in ("CoinGecko", "Twelve Data"):
        quotes = await p.quotes(name)
        if not quotes or not all(0 < q["price"] < 1e15 for q in quotes):
            raise ValueError()
    elif name == "Marketaux":
        payload = await p.news()
        if not isinstance(payload.get("data"), list):
            raise ValueError()
        if payload["data"]:
            return str(payload["data"][0]["published_at"])[:35]
    elif name == "Claude":
        from cloud_status import claude_metadata

        async with httpx.AsyncClient(timeout=6, trust_env=False) as client:
            result = await claude_metadata(client)
            record(name, metadata=result)
            if result != "metadata_verified":
                raise ValueError()
    elif name == "Ollama":
        async with httpx.AsyncClient(timeout=6, trust_env=False) as client:
            response = await client.get(p.model_url() + "/api/tags")
            response.raise_for_status()
            if p.config("OLLAMA_MODEL") not in {
                m["name"] for m in response.json()["models"]
            }:
                raise ValueError()
    elif name == "FRED":
        return str((await p.fred())["date"])
    elif name == "State Street":
        from knowledge import spy

        return (await spy())["report_date"].isoformat()
    elif name == "OpenFIGI":
        from knowledge import figi_candidates

        if not await figi_candidates("US0378331005"):
            raise ValueError()
    elif name == "GLEIF":
        doc = await p.fetch(
            "https://api.gleif.org/api/v1/lei-records", {"page[size]": 1}
        )
        if not doc["data"][0]["id"]:
            raise ValueError()
    elif name in ("SEC", "Fed", "ECB"):
        from newsroom import collect

        rows = await collect(name.lower())
        if not rows:
            raise ValueError()
        return max(row["published_at"] for row in rows)
    return None


async def probe(name):
    if not configured(name):
        return
    try:
        updated = await asyncio.wait_for(validate(name), timeout=23)
        record(name, updated=updated, checked=stamp(), validated=True)
    except Exception:
        record(
            name,
            "Nie potwierdzono poprawnej odpowiedzi",
            checked=stamp(),
            validated=False,
        )


@router.post("/test/{name}")
async def test(name: str):
    if name != "all" and name not in fields:
        raise HTTPException(404)
    if lock.locked():
        raise HTTPException(429, "Probe in progress")
    async with lock:
        await asyncio.gather(*(probe(key) for key in fields if name in ("all", key)))
        return providers()
