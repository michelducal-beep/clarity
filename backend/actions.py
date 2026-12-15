"""Source observations only. Never infer entitlement, tax, position conversion or payment."""

import hashlib
from datetime import datetime, UTC, date, timedelta
from decimal import Decimal, InvalidOperation
import re
import providers
import store
import live_features


def parse(kind, symbol, raw):
    if kind == "earnings":
        raw = raw["earnings"]
    if not isinstance(raw, list) or len(raw) > 5000:
        raise ValueError()
    events = {}
    for row in raw:
        if not isinstance(row, dict):
            raise ValueError()
        if kind == "earnings" and row["code"] != symbol:
            raise ValueError()
        day = date.fromisoformat(row["report_date" if kind == "earnings" else "date"])
        item = dict(
            kind=kind, date=str(day), symbol=symbol, source="EODHD", review=True
        )
        if kind == "splits":
            ratio = row["split"]
            if not re.fullmatch(r"[0-9.]{1,24}/[0-9.]{1,24}", ratio):
                raise ValueError()
            a, b = map(Decimal, ratio.split("/"))
            if min(a, b) <= 0:
                raise ValueError()
            item.update(ratio=ratio)
        elif kind == "div":
            value = Decimal(
                str(
                    row.get("unadjustedValue")
                    if row.get("unadjustedValue") is not None
                    else row["value"]
                )
            )
            if (
                not value.is_finite()
                or not 0 < value <= 10**12
                or not re.fullmatch("[A-Z]{3}", row["currency"])
            ):
                raise ValueError()
            payment = row.get("paymentDate")
            item.update(
                amount=str(value),
                currency=row["currency"],
                payment=str(date.fromisoformat(payment)) if payment else None,
                adjusted=row.get("unadjustedValue") is None,
            )
        key = kind + ":" + str(day)
        if key in events and events[key] != item:
            raise ValueError()
        events[key] = item
    return list(events.values())


async def refresh(asset_id, asset):
    try:
        source, symbol = live_features.mapping(asset)
        if source != "EODHD":
            raise ValueError()
    except (ValueError, TypeError, KeyError):
        return dict(status="invalid", items=[], missing=[])
    now = datetime.now(UTC)
    uid = hashlib.sha256((asset_id + "|" + symbol).encode()).hexdigest()
    prior = store.get_record("corporate_v1", uid)
    if (
        prior
        and prior["status"] == "success"
        and (now - datetime.fromisoformat(prior["checked"])).total_seconds() < 21600
    ):
        return prior
    missing = []
    items = []
    for kind in ("splits", "div", "earnings"):
        try:
            path = "calendar/earnings" if kind == "earnings" else kind + "/" + symbol
            params = {
                "api_token": providers.config("EODHD_API_KEY"),
                "fmt": "json",
                "from": str(now.date() - timedelta(days=365)),
                "to": str(now.date() + timedelta(days=90)),
            }
            if kind == "earnings":
                params["symbols"] = symbol
            rows = await providers.fetch("https://eodhd.com/api/" + path, params)
            items.extend(
                dict(r, observed=now.isoformat()) for r in parse(kind, symbol, rows)
            )
        except (
            ValueError,
            KeyError,
            TypeError,
            InvalidOperation,
            OverflowError,
            providers.IntegrationUnavailable,
        ):
            missing.append(kind)
            if prior:
                items.extend(r for r in prior["items"] if r["kind"] == kind)
    result = dict(
        status="provider_unavailable"
        if len(missing) == 3
        else "partial"
        if missing
        else "success",
        items=sorted(items, key=lambda r: r["date"], reverse=True),
        missing=missing,
        checked=now.isoformat(),
    )
    store.archive("corporate_v1", {uid: result})
    return result
