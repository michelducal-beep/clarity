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
    missing_dates = []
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
                    missing_dates.append({"at":str(day),"missing_asset":key})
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
    return dict(points=points, missing=missing, missing_dates=missing_dates, first=str(first), as_of=points[-1]["at"] if points else None, basis="historical_transactions", currency="USD")


def raw_marks(record, source, symbol, today, *, shift_crypto=True):
    # Reuse the canonical provenance validator, but use UNADJUSTED closes
    # to reconstruct actual units/cash; adjusted returns belong to risk.
    features.history_series(record, source, symbol, today)
    marks = {}
    crypto = source == "CoinGecko"
    for day, bar in record["bars"].items():
        raw = bar.get("price" if crypto else "close")
        if type(raw) not in (int, float):
            continue
        value = Decimal(str(raw))
        if not value.is_finite() or not 0 < value <= Decimal("1e18"):
            continue
        date_key = str(datetime.fromisoformat(day).date() - timedelta(days=int(crypto and shift_crypto)))
        marks[date_key] = value
    return marks


async def instrument_marks(ids, registry, today):
    """Read-only raw USD marks for canonical instrument IDs, never ledger rows."""
    ids = sorted(set(ids))
    if len(ids) > 50:
        raise HTTPException(422, "Maximum 50 historical instruments")
    series = {}
    unavailable = []
    rates = {}
    sources = {}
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
            marks = raw_marks(record, source, symbol, today)
            if fx is not None:
                fx_marks = raw_marks(fx, "EODHD", currency + "USD.FOREX", today)
                marks = {d: v * fx_marks[d] for d, v in marks.items() if d in fx_marks}
            if not marks and key not in unavailable:
                unavailable.append(key)
            series[key] = marks
            sources[key] = dict(source=source,symbol=symbol,retrieved=record["retrieved"],stale=stale,
                                close_basis="previous_utc_day" if crypto else "unadjusted_close",
                                fx_source=fx["source"] if fx else None,fx_symbol=fx["symbol"] if fx else None)
        except (
            ValueError,
            TypeError,
            KeyError,
            OverflowError,
            OSError,
            providers.IntegrationUnavailable,
        ):
            unavailable.append(key)
    return series, sources, unavailable


async def build(rows, registry):
    today = datetime.now(UTC).date()
    ids = sorted({r["asset_id"] for r in rows} - {"CASH"})
    series, sources, unavailable = await instrument_marks(ids, registry, today)
    result = reconstruct(rows, series, today)
    return dict(result, sources=sources, unavailable=unavailable, status="partial" if unavailable or result["missing"] else "success" if result["points"] else "insufficient_evidence")

