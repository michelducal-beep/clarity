"""Claude USD estimate with transactional preauthorization and conservative failure handling."""

import os
import re
import json
from datetime import datetime, UTC
from decimal import Decimal
from uuid import uuid4
import store
from usage import BudgetExceeded

KIND = "claude_cost_v1"


def config():
    values = []
    for suffix in ("INPUT_PER_MILLION", "OUTPUT_PER_MILLION", "DAY", "MONTH"):
        raw = os.getenv("CLARITY_CLAUDE_USD_" + suffix, "").strip()
        if raw and not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,9})?", raw):
            raise BudgetExceeded("Invalid budget")
        values.append(Decimal(raw) if raw else None)
    if any(v is not None for v in values) and (not values[0] or not values[1]):
        raise BudgetExceeded("Configure both prices")
    return values


def totals(sql, stamp):
    day = month = pending = Decimal(0)
    for uid, data in sql(
        "SELECT uid,payload FROM archive WHERE kind=? AND uid LIKE ?",
        (KIND, stamp[:7] + "%"),
    ).fetchall():
        row = json.loads(data)
        value = Decimal(row["amount"])
        month += value
        if uid.startswith(stamp[:10]):
            day += value
        if row["pending"]:
            pending += value
    return day, month, pending


def reserve():
    incoming, outgoing, day_limit, month_limit = config()
    if incoming is None:
        return None
    hold = (65536 * incoming + 4096 * outgoing) / 1000000
    stamp = datetime.now(UTC).isoformat()
    key = stamp[:10] + "-" + uuid4().hex
    with store.database() as sql:
        if os.getenv("DATABASE_URL"):
            sql("SELECT pg_advisory_xact_lock(hashtext(?))", (KIND,))
        else:
            sql("UPDATE archive SET updated=updated WHERE 0")
        day, month, _ = totals(sql, stamp)
        if (day_limit is not None and day + hold > day_limit) or (
            month_limit is not None and month + hold > month_limit
        ):
            raise BudgetExceeded("USD limit")
        row = dict(
            amount=str(hold),
            pending=True,
            incoming=str(incoming),
            outgoing=str(outgoing),
        )
        sql(
            "INSERT INTO archive(kind,uid,payload,updated) VALUES (?,?,?,?)",
            (KIND, key, json.dumps(row), stamp),
        )
    return key


def settle(key, usage):
    if not key or not isinstance(usage, dict):
        return
    a, b = usage.get("input_tokens"), usage.get("output_tokens")
    if any(type(x) is not int or not 0 <= x <= 10**9 for x in (a, b)):
        return
    record = store.get_record(KIND, key)
    if record and record["pending"]:
        cost = (
            Decimal(record["incoming"]) * a + Decimal(record["outgoing"]) * b
        ) / 1000000
        store.archive(KIND, {key: dict(record, amount=str(cost), pending=False)})


def report():
    with store.database() as sql:
        day, month, pending = totals(sql, datetime.now(UTC).isoformat())
    try:
        price, _, d, m = config()
    except BudgetExceeded:
        return dict(status="invalid_config")
    if price is None and not month:
        return None
    return dict(
        status="estimated",
        currency="USD",
        day=str(day),
        month=str(month),
        reserved_month=str(pending),
        day_cap=str(d) if d is not None else None,
        month_cap=str(m) if m is not None else None,
    )
