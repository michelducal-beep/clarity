"""Validate private ledger backups before inserting any rows."""

import re
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field, model_validator

import store
from providers import assets

router = APIRouter()
Book = Annotated[str, Query(max_length=40, pattern=r"^[\p{L}\p{N} _-]*$")]


class Trade(BaseModel, extra="forbid", strict=True, allow_inf_nan=False):
    id: str = Field(max_length=100)
    quantity: float = Field(ge=-1e9, le=1e9)
    at: str = Field(max_length=40)
    kind: Literal["trade", "cash", "dividend", "mark"] | None = None
    currency: Literal["PLN", "USD", "EUR"] = "PLN"
    fx: float = Field(default=1, ge=1e-8, le=1e5)
    fee: float = Field(default=0, ge=0, le=1e9)
    price: float | None = Field(default=None, ge=1e-8, le=1e9)
    nav: float | None = Field(default=None, ge=0, le=1e15)
    funding: Literal["auto", "cash"] = "auto"

    @model_validator(mode="after")
    def check_fields(self):
        if any(getattr(self, k) is None for k in self.model_fields_set):
            raise ValueError("Omit missing fields")
        if not self.quantity or self.quantity != round(self.quantity, 6):
            raise ValueError("Invalid quantity")
        if self.kind is None:
            if self.model_fields_set - {"at", "id", "quantity"}:
                raise ValueError("Missing kind")
        elif "currency" not in self.model_fields_set or (self.kind in ("trade", "mark")) != (
            self.price is not None
        ):
            raise ValueError("Check currency and execution price")
        if "funding" in self.model_fields_set and (
            self.kind != "trade" or self.quantity < 0
        ):
            raise ValueError("Funding applies only to purchases")
        if (
            self.currency == "PLN"
            and self.fx != 1
            or self.currency != "PLN"
            and "fx" not in self.model_fields_set
        ):
            raise ValueError("Check PLN conversion")
        if self.kind == "cash":
            if self.id != "CASH" or self.fee:
                raise ValueError("Invalid cash flow")
        elif self.id not in assets and (self.kind is None or not re.fullmatch(
            r"(USR|SEC):[a-zA-Z0-9._: -]{1,96}", self.id
        )):
            raise ValueError("Unknown asset")
        if self.kind is not None or self.at != "Import":
            parsed = datetime.fromisoformat(self.at)
            if (
                not parsed.tzinfo
                or parsed.isoformat(timespec="milliseconds").replace("+00:00", "Z")
                != self.at
                or not 0 < parsed.timestamp() <= datetime.now(timezone.utc).timestamp()
            ):
                raise ValueError("Expected UTC ISO timestamp")
        return self


class Snapshot(BaseModel, extra="forbid"):
    trades: list[Trade] = Field(max_length=10000)

    @model_validator(mode="after")
    def check_ledger(self):
        extra = {t.id for t in self.trades if t.kind != "cash" and t.id not in assets}
        if extra:
            from knowledge import registry
            if len(extra) > 500 or not extra <= registry().keys():
                raise ValueError("Register external instruments before backup")
        balances = dict.fromkeys(set(assets) | extra, 0)
        costs = dict.fromkeys(balances, 0.0)
        cash = 0.0
        previous = ""
        for t in self.trades:
            stamp = "" if t.at == "Import" else t.at
            if stamp < previous:
                raise ValueError("Nonchronological entries")
            previous = stamp
            if t.kind == "mark":
                if t.id not in extra or balances[t.id] <= 0 or t.quantity != 1 or t.fee or t.nav is not None:
                    raise ValueError("Invalid manual valuation")
            elif t.kind == "cash":
                cash += t.quantity * t.fx
            elif t.kind == "dividend":
                if balances[t.id] <= 0 or t.quantity <= t.fee:
                    raise ValueError("Invalid dividend")
                cash += (t.quantity - t.fee) * t.fx
            else:
                units = balances[t.id]
                new = round(units + t.quantity, 6)
                if not 0 <= new <= 1e9:
                    raise ValueError("Invalid balance")
                amount = (
                    (t.price or assets[t.id]["price"]) * t.quantity + t.fee
                ) * t.fx
                if t.quantity > 0:
                    if t.funding == "auto":
                        cash = max(cash, amount)
                    costs[t.id] += amount
                else:
                    costs[t.id] *= new / units
                cash -= amount
                balances[t.id] = new
            if not -1e-8 <= cash <= 1e15 or sum(costs.values()) > 1e15:
                raise ValueError("Invalid balance")
            cash = max(0.0, cash)
        return self


@router.post("/snapshots")
def snapshot(s: Snapshot, book: Book = ""):
    return {"id": store.save(s.model_dump(exclude_unset=True)["trades"], book)}


@router.get("/snapshots")
def restore(book: Book = ""):
    return {"trades": store.latest(book)}
