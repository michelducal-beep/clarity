"""Private USD ledger. Execution economics never use a current quote.

Amounts in requests are in transaction currency. One unit of that currency
was worth fx_usd USD at the time of execution. Purchases automatically fund
only a cash shortfall. No implicit funding for withdrawals, no short trades.
"""

import itertools
import json
import math
import os
import re
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal, localcontext
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import AwareDatetime, BaseModel, Field, model_validator

import store

ZERO = Decimal(0)
ONE = Decimal(1)
Amount = Annotated[Decimal, Field(gt=0, le=10**12, max_digits=25, decimal_places=12)]


class Trade(BaseModel, extra="forbid", allow_inf_nan=False):
    uid: str = Field(pattern=r"^[a-zA-Z0-9._:-]{1,100}$")
    asset_id: str = Field(min_length=1, max_length=100, pattern=r"^[^\x00-\x1f\x7f]+$")
    kind: Literal[
        "buy", "sell", "deposit", "withdraw", "dividend", "split", "spinoff", "exchange"
    ]
    parent_id: str | None = Field(default=None, min_length=1, max_length=100)
    cost_percent: Decimal | None = Field(default=None, gt=0, le=100, decimal_places=12)
    broker_ref: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9._:-]{1,80}$")
    quantity: Amount
    price: Amount | None = None
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")
    fx_usd: Amount = ONE
    fee: Decimal = Field(
        default=ZERO, ge=0, le=10**12, max_digits=25, decimal_places=12
    )
    at: AwareDatetime
    nav_before_usd: Decimal | None = Field(
        default=None, ge=0, le=10**18, decimal_places=12
    )

    @model_validator(mode="before")
    @classmethod
    def validate_input(cls, data):
        if isinstance(data, dict):
            if not isinstance(data.get("at"), (str, datetime)):
                raise ValueError("Expected timestamp with zone")  # noqa: TRY004
            for key in (
                "cost_percent",
                "quantity",
                "fee",
                "price",
                "fx_usd",
                "nav_before_usd",
            ):
                val = data.get(key)
                if val is not None and (
                    isinstance(val, bool)
                    or len(str(val)) > 60
                    or not re.fullmatch(
                        r"[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]{1,2})?", str(val)
                    )
                ):
                    raise ValueError("Invalid decimal")
        return data

    @model_validator(mode="after")
    def check_fields(self):
        if not datetime(1970, 1, 1, tzinfo=UTC) <= self.at <= datetime.now(UTC):
            raise ValueError("Execution time outside supported range")
        self.at = self.at.astimezone(UTC)
        if self.currency == "USD" and self.fx_usd != ONE:
            raise ValueError("USD conversion factor must equal 1")
        if self.currency != "USD" and "fx_usd" not in self.model_fields_set:
            raise ValueError("Supply the execution-date FX rate")
        if self.asset_id.strip() != self.asset_id or not self.asset_id:
            raise ValueError("Invalid asset ID")
        if self.kind in ("exchange", "spinoff"):
            if (
                not self.parent_id
                or self.parent_id in ("CASH", self.asset_id)
                or not self.broker_ref
                or self.currency != "USD"
                or self.fee
                or self.nav_before_usd is not None
                or not self.cost_percent
                or (self.kind == "exchange") != (self.cost_percent == 100)
            ):
                raise ValueError("Invalid broker allocation")
        elif any(
            v is not None for v in (self.parent_id, self.cost_percent, self.broker_ref)
        ):
            raise ValueError("Unexpected reorganization fields")
        if self.kind == "split" and (
            self.currency != "USD"
            or self.fee
            or self.nav_before_usd is not None
            or self.quantity == 1
        ):
            raise ValueError("Invalid split ratio or cash fields")
        cash = self.kind in ("deposit", "withdraw")
        if cash != (self.asset_id == "CASH") or (cash and self.fee):
            raise ValueError("Cash movements require CASH and net amount")
        if (self.kind in ("buy", "sell")) != (self.price is not None):
            raise ValueError("Supply a price only for trades")
        return self


def _namespace(book):
    if not isinstance(book, str) or not re.fullmatch(r"[\w -]{0,64}", book):
        raise HTTPException(422, "Invalid book name")
    return "live_trades:" + book


def _records(sql, namespace):
    data = sql("SELECT payload FROM archive WHERE kind=?", (namespace,)).fetchall()
    # Numeric ordinal resolves equal timestamps without depending on client UIDs.
    records = [json.loads(row[0]) for row in data]
    records.sort(key=lambda r: (r["time"], r["ordinal"]))
    return records


def _rows(sql, namespace):
    return [r["trade"] for r in _records(sql, namespace) if not r.get("cancelled")]


def trades(book: str) -> list[dict]:
    with store.database() as sql:
        return _rows(sql, _namespace(book))


def append(book: str, trade: Trade) -> None:
    namespace = _namespace(book)
    with store.database() as sql:
        _lock(sql, namespace)
        existing = sql(
            "SELECT payload FROM archive WHERE kind=? AND uid=?", (namespace, trade.uid)
        ).fetchone()
        if existing:
            if (
                json.loads(existing[0]).get("cancelled")
                or Trade.model_validate(json.loads(existing[0])["trade"]) != trade
            ):
                raise HTTPException(409, "Trade ID already used with different data")
            return
        records = _records(sql, namespace)
        if trade.broker_ref and any(
            r["trade"].get("broker_ref") == trade.broker_ref and not r.get("cancelled")
            for r in records
        ):
            raise HTTPException(409, "Broker entry already posted")
        rows = [r["trade"] for r in records if not r.get("cancelled")]
        if len(records) >= 10000:
            raise HTTPException(422, "Maximum 10000 entries per book")
        payload = trade.model_dump(mode="json")
        # Validate all subsequent operations when inserting a backdated trade.
        ordered = [Trade.model_validate(row) for row in rows] + [trade]
        ordered.sort(key=lambda t: t.at)
        _replay(ordered)
        record = {
            "time": trade.at.isoformat(timespec="microseconds"),
            "ordinal": len(records),
            "trade": payload,
        }
        sql(
            "INSERT INTO archive(kind,uid,payload,updated) VALUES (?,?,?,?)",
            (
                namespace,
                trade.uid,
                json.dumps(record),
                datetime.now(UTC).isoformat(),
            ),
        )


class State:
    def __init__(self):
        self.units = defaultdict(Decimal)
        self.costs = defaultdict(Decimal)
        self.cash = self.realized = self.fees = self.dividends = ZERO
        self.flows = []
        self.multiplier = ONE
        self.base = ZERO
        self.covered = True

    def fund(self, t, amount):
        if not amount:
            return
        before = t.nav_before_usd if any(self.units.values()) else self.cash
        if before is None:
            self.covered = False
        else:
            if before < self.cash or before + amount < 0:
                raise HTTPException(422, "Invalid pre-flow account valuation")
            if self.base > 0:
                self.multiplier *= before / self.base
            elif before:
                self.covered = False
            self.base = before + amount
        self.cash += amount
        self.flows.append((t.at, amount))


def _replay(entries, state=None):
    if state is None:
        state = State()
    with localcontext() as ctx:
        ctx.prec = 64
        for t in entries:
            asset, q, fx = t.asset_id, t.quantity, t.fx_usd
            state.fees += t.fee * fx
            if t.kind in ("deposit", "withdraw"):
                state.fund(t, q * fx if t.kind == "deposit" else -q * fx)
            elif t.kind in ("spinoff", "exchange"):
                parent = t.parent_id
                if state.units[parent] <= 0 or state.units[asset] + q > 10**18:
                    raise HTTPException(422, "Missing predecessor or invalid quantity")
                moved = state.costs[parent] * t.cost_percent / 100
                state.costs[parent] -= moved
                state.costs[asset] += moved
                state.units[asset] += q
                if t.kind == "exchange":
                    state.units[parent] = ZERO
            elif t.kind == "split":
                units = state.units[asset] * q
                if not Decimal("1e-12") <= units <= 10**18:
                    raise HTTPException(
                        422, "Split needs existing units and a supported ratio"
                    )
                state.units[asset] = units
            elif t.kind == "dividend":
                if state.units[asset] <= 0 or t.fee >= q:
                    raise HTTPException(422, "Invalid dividend")
                state.cash += (q - t.fee) * fx
                state.dividends += (q - t.fee) * fx
            elif t.kind == "buy":
                cost = (q * t.price + t.fee) * fx
                state.fund(t, max(ZERO, cost - state.cash))
                state.cash -= cost
                state.units[asset] += q
                state.costs[asset] += cost
            else:
                if state.units[asset] < q or q * t.price <= t.fee:
                    raise HTTPException(422, "Invalid sale")
                proceeds = (q * t.price - t.fee) * fx
                released = state.costs[asset] * q / state.units[asset]
                state.cash += proceeds
                state.realized += proceeds - released
                state.units[asset] -= q
                state.costs[asset] = (
                    state.costs[asset] - released if state.units[asset] else ZERO
                )
            if not ZERO <= state.cash <= 10**18 or sum(state.costs.values()) > 10**18:
                raise HTTPException(
                    422, "Insufficient balance or account limit exceeded"
                )
    return state


def positions(rows: list[dict]) -> dict[str, float]:
    state = _replay(Trade.model_validate(t) for t in rows)
    return {k: float(q) for k, q in state.units.items() if q > 0}


def _xirr(flows, total, today):
    # ACT/365, aggregated UTC days. Only one sign change allows a unique root.
    amounts = defaultdict(Decimal)
    for at, amount in flows:
        amounts[at.date()] -= amount
    amounts[today] += total
    data = [(d, float(v)) for d, v in sorted(amounts.items()) if v]
    if len(data) < 2 or data[0][1] >= 0 or data[-1][1] <= 0:
        return None
    if any(a[1] > 0 > b[1] for a, b in itertools.pairwise(data)):
        return None

    def npv(log_rate):
        anchor = data[0][0] if log_rate > 0 else data[-1][0]
        return math.fsum(
            v * math.exp((anchor - d).days * log_rate / 365) for d, v in data
        )

    lo, hi = -25.0, 25.0
    if npv(lo) < 0 or npv(hi) > 0:
        return None
    for _ in range(100):
        mid = (lo + hi) / 2
        if npv(mid) > 0:
            lo = mid
        else:
            hi = mid
    return math.expm1((lo + hi) / 2)


def value(rows: list[dict], quotes: dict[str, dict]) -> dict:
    state = _replay(Trade.model_validate(t) for t in rows)
    now = datetime.now(UTC)
    holdings, values, missing, stale = [], {}, [], []
    for asset, q in state.units.items():
        if not q:
            continue
        quote = quotes.get(asset) or {}
        price = quote.get("price_usd")
        valid = (
            quote.get("status") in ("success", "stale")
            and type(price) in (float, int)
            and 0 < price <= 1e18
        )
        if valid:
            values[asset] = q * Decimal(str(price))
            if quote["status"] == "stale":
                stale.append(asset)
        else:
            missing.append(asset)
        cost = state.costs[asset]
        holdings.append(
            {
                "asset_id": asset,
                "quantity": float(q),
                "cost_usd": float(cost),
                "average_cost_usd": float(cost / q),
                "price_usd": price if valid else None,
                "value_usd": float(values[asset]) if valid else None,
                "unrealized_usd": float(values[asset] - cost) if valid else None,
                "quote_status": quote.get("status") if valid else "missing",
            }
        )
    invested = sum(values.values(), ZERO)
    total = state.cash + invested
    twr = mwr = None
    if state.flows and not missing and not stale:
        if state.covered and (state.base or not total):
            result = (
                state.multiplier * (total / state.base if state.base else ONE) - ONE
            )
            if math.isfinite(float(result)):
                twr = float(result)
        mwr = _xirr(state.flows, total, now.date())
    return {
        "status": "partial" if missing else "stale" if stale else "success",
        "currency": "USD",
        "as_of": now.isoformat(),
        "method": "moving-average-usd-v1",
        "holdings": holdings,
        "missing": missing,
        "stale": stale,
        "cash_usd": float(state.cash),
        "invested_usd": None if missing else float(invested),
        "weight_basis": "invested_instruments_only",
        "account_weights": {} if missing or not total else {**{k: float(v / total) for k,v in values.items()}, "CASH": float(state.cash / total)},
        "total_usd": None if missing else float(total),
        "cost_usd": float(sum(state.costs.values())),
        "realized_usd": float(state.realized),
        "dividends_usd": float(state.dividends),
        "unrealized_usd": None
        if missing
        else float(invested - sum(state.costs.values())),
        "fees_usd": float(state.fees),
        "net_flows_usd": float(sum(v for _, v in state.flows)),
        "weights": {}
        if missing or not invested
        else {k: float(v / invested) for k, v in values.items()},
        "flows": [
            {"at": d.isoformat(), "amount_usd": float(v)} for d, v in state.flows
        ],
        "twr": twr,
        "mwr": mwr,
    }


def _lock(sql, namespace):
    if os.getenv("DATABASE_URL"):
        sql("SELECT pg_advisory_xact_lock(hashtext(?))", (namespace,))
    else:
        # Acquire the SQLite write lock before reading, even after a migration.
        sql("UPDATE archive SET updated=updated WHERE 0")


class Correction(BaseModel, extra="forbid"):
    before: Trade
    replacement: Trade | None
    reason: str = Field(min_length=3, max_length=250, pattern=r"\S")


def correct(book, change):
    namespace = _namespace(book)
    old, new = change.before, change.replacement
    if new and (
        new.uid != old.uid
        or new.kind != old.kind
        or new.asset_id != old.asset_id
        or new.parent_id != old.parent_id
        or new.broker_ref != old.broker_ref
    ):
        raise HTTPException(422, "Identity change requires cancellation")
    with store.database() as sql:
        _lock(sql, namespace)
        records = _records(sql, namespace)
        target = next((r for r in records if r["trade"]["uid"] == old.uid), None)
        if (
            not target
            or target.get("cancelled")
            or Trade.model_validate(target["trade"]) != old
        ):
            raise HTTPException(409, "Reload ledger")
        target.update(reason=change.reason, cancelled=new is None)
        if new:
            target.update(
                trade=new.model_dump(mode="json"),
                time=new.at.isoformat(timespec="microseconds"),
            )
        records.sort(key=lambda r: (r["time"], r["ordinal"]))
        _replay(
            Trade.model_validate(r["trade"]) for r in records if not r.get("cancelled")
        )
        sql(
            "UPDATE archive SET payload=?,updated=? WHERE kind=? AND uid=?",
            (json.dumps(target), datetime.now(UTC).isoformat(), namespace, old.uid),
        )


def audit(book, limit):
    with store.database() as sql:
        kind = _namespace(book)
        rows = sql(
            """SELECT uid,payload,updated FROM archive WHERE kind=?
        ORDER BY updated DESC,uid DESC LIMIT ?""",
            (kind, limit),
        ).fetchall()
        prior = sql(
            """SELECT uid,payload,superseded FROM archive_history WHERE kind=?
        ORDER BY id DESC LIMIT ?""",
            (kind, limit),
        ).fetchall()

    def entry(row, obsolete):
        record = json.loads(row[1])
        return dict(
            uid=row[0],
            trade=record["trade"],
            at=row[2],
            reason=record.get("reason"),
            state="superseded"
            if obsolete
            else "cancelled"
            if record.get("cancelled")
            else "active",
        )

    return dict(
        current=[entry(row, False) for row in rows],
        previous=[entry(row, True) for row in prior],
    )
