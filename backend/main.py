import math
import os
from datetime import datetime
from pathlib import Path
from typing import Annotated

import numpy as np
import store
from demo_data import demo_returns
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from impact import event_study
from pipeline import feed, research, utc
from providers import assets, config, fetch, quotes
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).with_name(".env"), encoding="utf-8-sig")
app = FastAPI(title="Clarity Demo API", version="0.1.0")


class RiskRequest(BaseModel):
    weights: list[float] = Field(min_length=1, max_length=100)
    returns: list[
        Annotated[list[Annotated[float, Field(ge=-1, le=100)]], Field(max_length=100)]
    ] = Field(min_length=30, max_length=5000)


@app.get("/health")
def health():
    return {"status": "ok", "api_version": 1}


@app.post("/risk")
def risk(req: RiskRequest):
    try:
        w = np.asarray(req.weights, dtype=float)
        r = np.asarray(req.returns, dtype=float)
    except ValueError:
        raise HTTPException(422, "Returns must be rectangular")
    if (
        r.ndim != 2
        or r.shape[1] != len(w)
        or not np.isfinite(r).all()
        or not np.isfinite(w).all()
        or (w < 0).any()
        or not np.isclose(w.sum(), 1, atol=1e-8, rtol=0)
    ):
        raise HTTPException(422, "Invalid aligned daily returns or long-only weights")
    cov = np.atleast_2d(np.cov(r, rowvar=False, ddof=1)) * 252
    variance = float(w @ cov @ w)
    vol = float(np.sqrt(max(variance, 0)))
    contribution = (w * (cov @ w) / vol).tolist() if vol > 0 else None
    std = np.sqrt(np.diag(cov))
    corr = [
        [
            float(np.clip(cov[i, j] / (std[i] * std[j]), -1, 1))
            if std[i] * std[j] > 0
            else None
            for j in range(len(w))
        ]
        for i in range(len(w))
    ]
    return {
        "annualized_volatility": vol,
        "risk_contribution": contribution,
        "correlation": corr,
        "effective_positions_hhi": float(1 / (w @ w)),
        "observations": len(r),
        "method": "sample covariance, 252 trading days",
    }


from datetime import date

from providers import IntegrationUnavailable, eod_history, news
from quant import analyze, bootstrap, simulate


class SimulationRequest(RiskRequest):
    new_returns: list[float] = Field(max_length=5000)
    allocation: float = Field(ge=0, le=1)


class FutureRequest(RiskRequest):
    initial: float = Field(gt=0, le=1e12)
    days: int = Field(default=252, ge=1, le=2520)
    paths: int = Field(default=1000, ge=1, le=5000)


def calculate(fn, *args):
    try:
        return fn(*args)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.post("/risk/advanced")
def advanced(req: RiskRequest):
    return calculate(analyze, req.weights, req.returns)


@app.post("/simulate")
def simulation(req: SimulationRequest):
    return calculate(
        simulate, req.weights, req.returns, req.new_returns, req.allocation
    )


@app.post("/future")
def future(req: FutureRequest):
    return calculate(
        bootstrap, req.weights, req.returns, req.initial, req.days, req.paths
    )


@app.get("/market/history/{symbol}")
async def history(symbol: str, start: date, end: date):
    if start > end:
        raise HTTPException(422, "Invalid date range")
    try:
        return await eod_history(symbol, str(start), str(end))
    except IntegrationUnavailable as exc:
        raise HTTPException(503, str(exc))
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.get("/news")
async def news_feed():
    try:
        return await news()
    except IntegrationUnavailable as exc:
        raise HTTPException(503, str(exc))


from demo_data import select_returns


class DemoPortfolio(BaseModel):
    assets: list[str] = Field(min_length=1, max_length=6)
    weights: list[float] = Field(min_length=1, max_length=6)


@app.post("/demo/risk")
def demo_risk(req: DemoPortfolio):
    try:
        return {
            "source": "synthetic",
            "result": analyze(req.weights, select_returns(req.assets)),
        }
    except ValueError as exc:
        raise HTTPException(422, str(exc))


import boundary

boundary.install(app)


@app.exception_handler(IntegrationUnavailable)
async def unavailable(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=503)


@app.get("/status")
def status():
    with store.database() as sql:
        sql("SELECT 1")
    return {
        "storage": "PostgreSQL" if os.getenv("DATABASE_URL") else "SQLite",
        "providers": [
            k
            for k in (
                "EODHD_API_KEY",
                "MARKETAUX_API_KEY",
                "TWELVE_DATA_API_KEY",
                "COINGECKO_API_KEY",
                "OLLAMA_MODEL",
                "SEC_USER_AGENT",
                "ANTHROPIC_API_KEY",
                "FRED_API_KEY",
            )
            if os.getenv(k)
        ],
    }


from ledger import router as ledger_router

app.include_router(ledger_router)


@app.get("/studies/{index}")
def study(index: int):
    if index not in range(3):
        raise HTTPException(404)
    r = demo_returns()
    a, b = [(1, 4), (0, 1), (3, 1)][index]
    return {
        "source": "synthetic",
        "asset": list(assets)[a],
        "benchmark": list(assets)[b],
        "horizon": 5,
        **event_study(r[:, a], r[:, b], range(15, 500, [24, 30, 90][index])),
    }


class Research(DemoPortfolio):
    units: list[Annotated[float, Field(gt=0, le=1e9)]] | None = Field(
        default=None, max_length=6
    )


@app.post("/research")
async def history_risk(req: Research):
    try:
        if (
            len(req.weights) != len(req.assets)
            or min(req.weights) < 0
            or not math.isclose(sum(req.weights), 1, abs_tol=1e-8)
        ):
            raise ValueError("Invalid weights")
        return await research(req.assets, req.weights, req.units)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


class Feed(BaseModel):
    weights: list[float] = Field(min_length=6, max_length=6)


@app.post("/feed")
async def articles(req: Feed):
    if min(req.weights) < 0 or not math.isclose(sum(req.weights), 1, abs_tol=1e-8):
        raise HTTPException(422, "Invalid weights")
    return await feed(req.weights)


@app.get("/quotes")
async def prices():
    try:
        items = await quotes()
        if not items or any(
            not math.isfinite(x["price"]) or x["price"] <= 0 for x in items
        ):
            raise IntegrationUnavailable("No quotes")
        return [dict(x, at=utc()) for x in items]
    except (ValueError, TypeError, KeyError, AttributeError):
        raise IntegrationUnavailable("Invalid quotes")


@app.get("/catalog/sec")
async def catalog_sec():
    data = await fetch(
        "https://www.sec.gov/files/company_tickers_exchange.json",
        {},
        {"User-Agent": config("SEC_USER_AGENT")},
    )
    try:
        profiles = [dict(zip(data["fields"], row)) for row in data["data"]]
        profiles = [
            dict(p, source="SEC", retrieved=utc())
            for p in profiles
            if p.get("ticker") and p.get("exchange")
        ][:100]
        store.archive("profiles", {str(p["cik"]) + p["ticker"]: p for p in profiles})
        return profiles
    except (KeyError, TypeError):
        raise IntegrationUnavailable("Invalid SEC response")


import quant_lab, research_lab, newsroom, knowledge, connections

for module in (quant_lab, research_lab, newsroom, knowledge, connections):
    app.include_router(module.router)
from evidence import router

app.include_router(router)

from intelligence import router as intelligence_router

app.include_router(intelligence_router)
from live import router as live_router

app.include_router(live_router)
from factory import router as factory_router
app.include_router(factory_router)
from push import router as push_router

app.include_router(push_router)

dist = Path(__file__).resolve().parents[1] / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
