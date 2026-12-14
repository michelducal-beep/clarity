"""Single-user import of independently reviewed research inputs."""

from datetime import datetime, timezone, date
from typing import Annotated, Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, AwareDatetime
from providers import assets, ecb, fred
from pipeline import ingest, feed
from impact import historical_analogues
import store

router = APIRouter()
studies = [
    ("rates", "SPY", "VWCE"),
    ("earnings", "NVDA", "SPY"),
    ("liquidity", "BTC", "SPY"),
]


class Reviewed(BaseModel, extra="forbid"):
    evidence: str = Field(min_length=5, max_length=1000)
    verified: Literal[True]
    observed_at: AwareDatetime


class Outcome(Reviewed):
    index: int = Field(ge=0, le=2)
    outcome_date: date
    asset_return: float = Field(ge=-1, le=100)
    benchmark_return: float = Field(ge=-1, le=100)


@router.post("/outcomes")
def import_events(rows: list[Outcome]):
    entries = {}
    for row in rows:
        day = row.observed_at.astimezone(timezone.utc).date()
        if not day < row.outcome_date < datetime.now(timezone.utc).date():
            raise HTTPException(422, "Invalid event window")
        kind, asset, benchmark = studies[row.index]
        entries[f"{kind}:{day}"] = dict(
            row.model_dump(mode="json"),
            type=kind,
            asset=asset,
            benchmark=benchmark,
            horizon="5d",
            abnormal_return=row.asset_return - row.benchmark_return,
        )
    store.archive("outcomes", entries)
    return {"stored": len(entries)}


@router.get("/analogues/{index}")
def analogues(index: int, as_of: date | None = None):
    if index not in range(len(studies)):
        raise HTTPException(404)
    kind, asset, benchmark = studies[index]
    cutoff = min(as_of or date.today(), date.today())
    return dict(
        asset=asset,
        benchmark=benchmark,
        **historical_analogues(
            store.records("outcomes"), kind, asset, "5d", str(cutoff)
        ),
    )


class Allocation(BaseModel):
    weights: list[Annotated[float, Field(ge=0, le=1)]] = Field(
        min_length=len(assets), max_length=len(assets)
    )


@router.post("/ecb")
async def headlines(req: Allocation):
    if abs(sum(req.weights) - 1) > 1e-8:
        raise HTTPException(422)
    return await feed(req.weights, await ecb())


@router.get("/fred")
async def rate():
    return await fred()


@router.post("/notifications")
def notifications(req: Allocation):
    if abs(sum(req.weights) - 1) > 1e-8:
        raise HTTPException(422)
    rows = [dict(r, published_at=r["published"]) for r in store.records("news",limit=500)]
    items = ingest(rows, req.weights, store.records("edges"), store.records("holdings"))
    return sorted(
        (x for x in items.values() if x["share"] > 0),
        key=lambda x: datetime.fromisoformat(x["published"]),
        reverse=True,
    )[:30]
