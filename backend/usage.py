"""Persist upstream attempts before sending. UTC windows shared by all books."""

import json
import os
import re
from datetime import datetime, timezone

import store


class BudgetExceeded(RuntimeError):
    pass


def limits(name):
    prefix = "CLARITY_" + re.sub("[^A-Z0-9]", "_", name.upper())
    caps = {}
    for period in ("DAY", "MONTH"):
        raw = os.getenv(f"{prefix}_{period}_LIMIT", "").strip()
        if raw and not re.fullmatch(r"[0-9]{1,9}", raw):
            raise BudgetExceeded("Invalid provider budget")
        caps[period] = int(raw) if raw else None
    return caps


def counters():
    return dict(calls=0, input_tokens=0, output_tokens=0, metered_responses=0)


def read(sql, name, stamp):
    kind = "usage:" + name
    today, month = counters(), counters()
    for day, payload in sql(
        "SELECT uid,payload FROM archive WHERE kind=? AND uid LIKE ?",
        (kind, stamp[:7] + "%"),
    ).fetchall():
        row = json.loads(payload)
        if day == stamp[:10]:
            today = row
        for key in month:
            month[key] += row[key]
    return today, month


def charge(name, ticket=None, usage=None, *, units=1):
    if type(units) is not int or not 1<=units<=100:raise BudgetExceeded("Invalid provider units")
    stamp = ticket or datetime.now(timezone.utc).isoformat()
    kind = "usage:" + name
    with store.database() as sql:
        if os.getenv("DATABASE_URL"):
            sql("SELECT pg_advisory_xact_lock(hashtext(?))", (kind,))
        else:
            sql("UPDATE archive SET updated=updated WHERE 0")
        today, month = read(sql, name, stamp)
        if ticket is None:
            for period, row in (("DAY", today), ("MONTH", month)):
                cap = limits(name)[period]
                if cap is not None and row["calls"] + units > cap:
                    raise BudgetExceeded("Provider request limit")
            today["calls"] += units
        else:
            fields = ("input_tokens", "output_tokens")
            if not isinstance(usage, dict) or not all(
                type(usage.get(k)) is int and 0 <= usage[k] <= 10**9 for k in fields
            ):
                return stamp
            for key in fields:
                today[key] += usage[key]
            today["metered_responses"] += 1
        sql(
            "INSERT INTO archive(kind,uid,payload,updated) VALUES (?,?,?,?) "
            "ON CONFLICT(kind,uid) DO UPDATE SET payload=excluded.payload,updated=excluded.updated",
            (
                kind,
                stamp[:10],
                json.dumps(today),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
    return stamp


def overview(names):
    stamp = datetime.now(timezone.utc).isoformat()
    result = {}
    with store.database() as sql:
        for name in sorted(set(names)):
            day, month = read(sql, name, stamp)
            try:
                caps = limits(name)
            except BudgetExceeded:
                caps = {"invalid": True}
            result[name] = dict(day=day, month=month, limits=caps, cost=None)
    return dict(as_of=stamp, providers=result)
