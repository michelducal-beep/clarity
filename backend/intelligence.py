"""Private, explicitly requested cloud interpretation of archived news."""
import asyncio
import hashlib
import json
import os
from datetime import datetime
from cachetools import TTLCache
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Literal
import store
import claude_analysis
from research_lab import for_news

router = APIRouter(prefix="/intelligence")
cache = TTLCache(maxsize=128, ttl=3600)
lock = asyncio.Lock()
attempts = TTLCache(maxsize=1, ttl=86400)

class Consent(BaseModel, extra="forbid"):
    consent: Literal[True]

def context(uid):
    row = store.get_record("news", uid)
    if not row:
        raise HTTPException(404, "News not found")
    title = row["title"]
    published = datetime.fromisoformat(row["published"])
    symbols = list(dict.fromkeys(row.get("assets", [])))[:10]
    history = {s: for_news(title, row["category"], s, published) for s in symbols}
    return {
        "event": {"title": title, "category": row["category"],
                  "published": row["published"], "source": row.get("source")},
        "assets": symbols,
        "historical_data": history,
        "market_sentiment": None,
        "portfolio_exposure": None,
        "market_expectations": None,
        "evidence_ids": [uid],
        "limitations": ["Archived headline, not verified full article",
                        "Historical statistics are descriptive excess returns, not forecasts"],
    }

@router.get("/news/{uid}/context")
def news_context(uid: str):
    return context(uid)

@router.post("/news/{uid}/analysis")
async def news_analysis(uid: str, req: Consent):
    if os.getenv("CLARITY_CLOUD_AI_ENABLED") != "1":
        raise HTTPException(503, "Cloud AI disabled")
    evidence = await asyncio.to_thread(context, uid)
    key = hashlib.sha256(json.dumps([evidence, claude_analysis.PROMPT_VERSION,
        os.getenv("ANTHROPIC_MODEL")], sort_keys=True).encode()).hexdigest()
    async with lock:
        if key in cache:
            return dict(cache[key], cached=True)
        if attempts.get("count", 0) >= 10:
            raise HTTPException(429, "Cloud analysis session limit reached")
        attempts["count"] = attempts.get("count", 0) + 1
        try:
            result = await claude_analysis.analyze(evidence)
        except (RuntimeError, ValueError):
            raise HTTPException(502, "Cloud analysis unavailable") from None
        response = dict(result, charts={"historical": evidence["historical_data"],
            "sentiment": None, "portfolio_exposure": None})
        cache[key] = response
        return dict(response, cached=False)
