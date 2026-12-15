"""UTC end-of-day book. Missing prices never inherit a previous mark."""

from datetime import datetime, UTC, timedelta
from decimal import Decimal, localcontext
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
    day = max(first, today - timedelta(days=365))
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
                if price is None:
                    missing += 1
                    break
                value += units * Decimal(str(price))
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
    for key in ids:
        try:
            source, symbol = features.mapping(registry[key])
            crypto = source == "CoinGecko"
            record, stale = await features.history(source, symbol, today)
            if stale:
                unavailable.append(key)
            # A midnight observation ends the preceding UTC day.
            series[key] = {
                str(
                    datetime.fromisoformat(d).date() - timedelta(days=int(crypto))
                ): bar.get("price" if crypto else "close")
                for d, bar in record["bars"].items()
            }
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
