"""UTC end-of-day book. Missing prices never inherit a previous mark."""

from datetime import datetime, UTC, timedelta
from decimal import Decimal, InvalidOperation, localcontext
import re
import live_book as ledger
import live_features as features
import providers
from fastapi import HTTPException


def reconstruct(rows, series, today):
    trades = iter(
        sorted((ledger.Trade.model_validate(r) for r in rows), key=lambda t: t.at)
    )
    next_trade = next(trades, None)
    if not next_trade:
        return dict(points=[], missing=0)
    first = next_trade.at.date()
    day = max(first, today - timedelta(days=366))
    state = ledger.State()
    points = []
    missing = 0
    net = Decimal(0)
    with localcontext() as ctx:
        ctx.prec = 64
        while day < today:
            batch = []
            while next_trade and next_trade.at.date() <= day:
                batch.append(next_trade)
                next_trade = next(trades, None)
            count = len(state.flows)
            ledger._replay(batch, state)
            net += sum(f[1] for f in state.flows[count:])
            value = state.cash
            for key, units in state.units.items():
                if not units:
                    continue
                price = series.get(key, {}).get(str(day))
                try:
                    mark = Decimal(str(price))
                    if not mark.is_finite() or not 0 < mark <= Decimal("1e18"):
                        raise ValueError("Invalid mark")
                except (InvalidOperation, ValueError, TypeError):
                    missing += 1
                    break
                value += units * mark
            else:
                twr = (
                    state.multiplier * value / state.base - 1
                    if state.covered and state.base
                    else None
                )
                points.append(
                    dict(
                        at=str(day),
                        value=float(value),
                        net=float(net),
                        profit=float(value - net),
                        twr=float(twr * 100) if twr is not None else None,
                    )
                )
            day += timedelta(days=1)
    return dict(points=points, missing=missing, first=str(first))


async def build(rows, registry):
    today = datetime.now(UTC).date()
    ids = sorted({r["asset_id"] for r in rows} - {"CASH"})
    if len(ids) > 50:
        raise HTTPException(422, "Maximum 50 historical instruments")
    series = {}
    unavailable = []
    rates = {}
    for key in ids:
        try:
            item = registry[key]
            currency = item.get("currency")
            local = item.get("kind") != "crypto" and currency not in (None, "USD")
            if local and (
                not re.fullmatch("[A-Z]{3}", currency)
                or not (item["providers"].get("eod") or item["providers"].get("eodhd"))
            ):
                raise ValueError()
            source, symbol = features.mapping(item, local_price=local)
            if local and symbol.endswith((".US", ".FOREX")):
                raise ValueError()
            crypto = source == "CoinGecko"
            record, stale = await features.history(
                source, symbol, today, 365 if crypto else 366
            )
            fx = None
            if local:
                if currency not in rates:
                    rates[currency] = await features.history(
                        "EODHD", currency + "USD.FOREX", today, 366
                    )
                fx, fx_stale = rates[currency]
                stale = stale or fx_stale
            if stale:
                unavailable.append(key)
            # A midnight observation ends the preceding UTC day.
            marks = {
                str(
                    datetime.fromisoformat(d).date() - timedelta(days=int(crypto))
                ): bar.get("price" if crypto else "close")
                for d, bar in record["bars"].items()
            }
            if fx is not None:
                marks = {
                    d: Decimal(str(v)) * Decimal(str(fx["bars"][d]["close"]))
                    for d, v in marks.items()
                    if v is not None and fx["bars"].get(d, {}).get("close")
                }
            series[key] = marks
        except (
            ValueError,
            TypeError,
            KeyError,
            OverflowError,
            OSError,
            providers.IntegrationUnavailable,
        ):
            unavailable.append(key)
    return dict(**reconstruct(rows, series, today), unavailable=unavailable)
