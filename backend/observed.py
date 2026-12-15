"""Forward collection from cached bars only. Never promote to verified Research Lab."""

from datetime import datetime, UTC, timedelta
from statistics import median
import hashlib
import math
import live_features as lf
import store

QUEUE = "observed_pending_v1"
DONE = "observed_closed_v1"


def capture(items, registry):
    now = datetime.now(UTC)
    rows = {}
    for event in items:
        if event.get("stale") or datetime.fromisoformat(event["published"]) > now:
            continue
        for key, link in event["evidence"].items():
            if link.get("evidence") != "provider_entity":
                continue
            try:
                source, symbol = lf.mapping(registry[key])
            except (KeyError, ValueError, TypeError):
                continue
            ref = "SPY.US" if source == "EODHD" else "bitcoin"
            if ref == symbol:
                continue
            uid = hashlib.sha256((event["id"] + "|" + key).encode()).hexdigest()
            if not store.get_record(QUEUE, uid):
                rows[uid] = dict(
                    uid=uid,
                    event=event["id"],
                    asset=key,
                    category=event["category"],
                    source=source,
                    symbol=symbol,
                    benchmark=ref,
                    seen=now.isoformat(),
                    published=event["published"],
                )
    store.archive(QUEUE, rows)


def settle():
    now = datetime.now(UTC)
    cache = {}

    def prices(source, symbol):
        uid = f"{lf.VERSION}:{source}:{symbol}"
        if uid not in cache:
            row = store.get_record("live_bars", uid)
            cache[uid] = row["bars"] if row else {}
        return cache[uid]

    updates = {}
    pending = store.records(QUEUE, limit=3000)
    existing = store.batch(
        DONE, [r["uid"] + ":" + str(n) for r in pending for n in (1, 5, 10, 20, 60)]
    )
    for row in pending:
        if row["uid"] + ":60" in existing:
            continue
        seen = datetime.fromisoformat(row["seen"]).date()
        if (now.date() - seen).days > 180:
            continue
        a, b = [prices(row["source"], row[k]) for k in ("symbol", "benchmark")]
        days = sorted(
            d for d in a.keys() & b.keys() if str(seen) < d < str(now.date())
        )[:61]
        if len(days) < 2 or days[0] > str(seen + timedelta(days=5)):
            continue
        for n in (1, 5, 10, 20, 60):
            if len(days) <= n:
                break
            key = row["uid"] + ":" + str(n)
            if key in existing:
                continue
            if any(
                (datetime.fromisoformat(y) - datetime.fromisoformat(x)).days > 5
                for x, y in zip(days[:n], days[1 : n + 1])
            ):
                break
            try:
                x, y = [
                    lf.number(t[days[n]]["price"]) / lf.number(t[days[0]]["price"]) - 1
                    for t in (a, b)
                ]
            except (KeyError, TypeError, ValueError, ArithmeticError):
                continue
            if math.isfinite(x - y):
                updates[key] = dict(
                    row,
                    horizon=n,
                    start=days[0],
                    end=days[n],
                    closed=now.isoformat(),
                    asset_return=x,
                    benchmark_return=y,
                    excess=x - y,
                )
    store.archive(DONE, updates)
    return len(updates)


def summarize(event, keys):
    groups = {}
    for row in store.records(DONE, limit=5000):
        if (
            row["asset"] not in keys
            or row["category"] != event["category"]
            or row["event"] == event["id"]
            or datetime.fromisoformat(row["closed"])
            >= datetime.fromisoformat(event["published"])
        ):
            continue
        group = (row["asset"], row["benchmark"], row["horizon"], row["symbol"])
        groups.setdefault(group, {})[row["start"]] = row["excess"]
    return [
        dict(
            asset=k,
            benchmark=b,
            horizon=h,
            symbol=s,
            count=len(values),
            median=median(values.values()) if len(values) >= 5 else None,
        )
        for (k, b, h, s), values in sorted(groups.items())
    ]


async def daily(weights, registry):
    """Refresh only eligible held assets with outstanding observations."""
    import asyncio
    import providers

    today = datetime.now(UTC).date()
    pending = store.records(QUEUE, limit=3000)
    done = store.batch(DONE, [r["uid"] + ":60" for r in pending])
    required = set()
    for r in pending:
        if r["asset"] not in weights or r["uid"] + ":60" in done:
            continue
        if not 1 < (today - datetime.fromisoformat(r["seen"]).date()).days <= 180:
            continue
        try:
            if lf.mapping(registry[r["asset"]]) != (r["source"], r["symbol"]):
                continue
        except (ValueError, TypeError, KeyError):
            continue
        required.update((r["source"], r[k]) for k in ("symbol", "benchmark"))
    failed = 0
    for source, symbol in sorted(required):
        try:
            _, stale = await lf.history(source, symbol, today)
            failed += int(stale)
        except (
            providers.IntegrationUnavailable,
            ValueError,
            TypeError,
            KeyError,
            OverflowError,
            OSError,
        ):
            failed += 1
    return dict(
        status="partial" if failed else "success",
        closed=await asyncio.to_thread(settle),
        series=len(required),
        failed=failed,
    )
