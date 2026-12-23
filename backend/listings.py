"""Owner-confirmed listing events. Historical rows keep their original internal ID."""

import json
import os
from datetime import datetime, UTC
from typing import Literal
from fastapi import HTTPException
from pydantic import AwareDatetime, BaseModel, Field
import store

KIND = "listing_events_v1"


class Event(BaseModel, extra="forbid"):
    asset_id: str = Field(min_length=1, max_length=100)
    previous: str = Field(pattern=r"^[A-Z0-9][A-Z0-9.\-]{0,29}$")
    ticker: str = Field(pattern=r"^[A-Z0-9][A-Z0-9.\-]{0,29}$")
    status: Literal["active", "suspended", "delisted"]
    effective: AwareDatetime
    evidence: str = Field(min_length=8, max_length=500)
    identity: str = Field(min_length=1, max_length=100)


def apply(rows):
    for entry in store.records(KIND):
        row = rows.get(entry["id"])
        if not row:
            continue
        row["listing_history"] = entry["events"]
        change = entry["events"][-1]
        row.update(
            ticker=change["ticker"],
            activity=change["status"],
            listing_revision=change["effective"],
        )
        if row["kind"] == "equity":
            row["providers"]["twelve"] = row["ticker"]
            if row["providers"].get("eod", "").endswith(".US"):
                row["providers"]["eod"] = row["ticker"].replace(".", "-") + ".US"
    return rows


def register(event, registry):
    row = registry.get(event.asset_id)
    if not row:
        raise HTTPException(404, "Unknown listing")
    identity = (
        row.get("isin")
        or row["providers"].get("coingecko")
        or row["providers"].get("sec")
    )
    if not identity or identity != event.identity or not event.evidence.strip():
        raise HTTPException(422, "Identity or source missing")
    if event.effective > datetime.now(UTC):
        raise HTTPException(422, "Future change")
    # Serialize registration using a single transaction. Validate against fresh stored revisions.
    with store.database() as sql:
        if os.getenv("DATABASE_URL"):
            sql("SELECT pg_advisory_xact_lock(hashtext(?))", (KIND,))
        else:
            sql("UPDATE archive SET updated=updated WHERE 0")
        changes = {
            k: json.loads(v)["events"]
            for k, v in sql(
                "SELECT uid,payload FROM archive WHERE kind=?", (KIND,)
            ).fetchall()
        }
        past = changes.get(event.asset_id, [])
        update = event.model_dump(mode="json")
        if past and past[-1] == update:
            return dict(status="unchanged")
        previous = past[-1]["ticker"] if past else row["ticker"]
        if event.previous != previous or (
            past and datetime.fromisoformat(past[-1]["effective"]) >= event.effective
        ):
            raise HTTPException(409, "Outdated listing")
        for key, other in registry.items():
            if key == event.asset_id or other.get("mic") != row.get("mic"):
                continue
            ticker = changes[key][-1]["ticker"] if key in changes else other["ticker"]
            if row.get("mic") and event.ticker == ticker:
                raise HTTPException(409, "Conflicting listing")
        payload = dict(id=event.asset_id, events=past + [update])
        sql(
            "INSERT INTO archive(kind,uid,payload,updated) VALUES(?,?,?,?) ON CONFLICT(kind,uid) DO UPDATE SET payload=excluded.payload,updated=excluded.updated",
            (KIND, event.asset_id, json.dumps(payload), datetime.now(UTC).isoformat()),
        )
    return dict(status="recorded", asset_id=event.asset_id)
