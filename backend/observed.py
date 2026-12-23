"""Forward collection from cached bars only. Never promote to verified Research Lab."""

from datetime import datetime, UTC, timedelta
from statistics import median
import hashlib
import math
import live_features as lf
import impact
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
                    event_revision=event.get("revision"),
                    analysis_status=event.get("analysis_status"),
                    method="forward common USD closes after observation; benchmark-relative",
                )
    if rows:
        with store.database(serialized=True) as sql:
            for k, row in rows.items():
                if not sql("SELECT 1 FROM archive WHERE kind=? AND uid=?", (QUEUE, k)).fetchone():
                    store.archive_in(sql, QUEUE, {k: row})


def settle():
    now = datetime.now(UTC)
    cache = {}
    metadata = {}

    def prices(source, symbol):
        uid = f"{lf.VERSION}:{source}:{symbol}"
        if uid not in cache:
            row = store.get_record("live_bars", uid)
            cache[uid] = row["bars"] if row else {}
            metadata[(source,symbol)] = {k:row.get(k) for k in ("source","symbol","retrieved","version")} if row else {}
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
                # Same common closes; no post-event values enter estimation.
                pre=sorted(d for d in a.keys() & b.keys() if d < days[0])[-122:]
                window_days=pre+days[:n+1]
                market_model={"status":"insufficient_evidence","reason":"missing_or_gapped_pre_event_window"}
                if len(pre)>=121 and all((datetime.fromisoformat(v)-datetime.fromisoformat(u)).days<=5 for u,v in zip(window_days,window_days[1:])):
                    try:
                        aa,bb=([lf.number(t[v]["price"])/lf.number(t[u]["price"])-1 for u,v in zip(window_days,window_days[1:])] for t in (a,b))
                        market_model=impact.market_model_reaction(aa,bb,len(pre),n)
                    except (KeyError,ValueError,TypeError,ArithmeticError):
                        pass
                try:
                    bars_used = {name:[{"date":d,"price":lf.number(t[d]["price"])} for d in days[:n+1]]
                                 for name,t in (("asset",a),("benchmark",b))}
                except (KeyError,ValueError,TypeError,ArithmeticError):
                    continue
                receipts = {name:metadata[(row["source"],row[field])] for name,field in (("asset","symbol"),("benchmark","benchmark"))}
                provenance = dict(series=receipts, closes=bars_used, currency="USD", method="common daily adjusted closes for equities / USD prices for crypto")
                proof_complete = all(v.get("source")==row["source"] and v.get("symbol")==row[field] and v.get("retrieved") and v.get("version")==lf.VERSION
                                     for name,field in (("asset","symbol"),("benchmark","benchmark")) for v in [receipts[name]])
                import news_events
                updates[key] = dict(
                    row,
                    horizon=n,
                    start=days[0],
                    end=days[n],
                    closed=now.isoformat(),
                    asset_return=x,
                    benchmark_return=y,
                    excess=x - y,
                    market_model=market_model,
                    price_receipt=provenance, price_receipt_hash=news_events.digest(provenance),
                    review_eligible=bool(proof_complete and row.get("event_revision")),
                    validation_status="observed_unverified",
                    limitations=["non_causal", "other_concurrent_events_not_controlled"],
                )
    written = 0
    if updates:
        with store.database(serialized=True) as sql:
            for k, row in updates.items():
                if not sql("SELECT 1 FROM archive WHERE kind=? AND uid=?", (DONE, k)).fetchone():
                    store.archive_in(sql, DONE, {k: row})
                    written += 1
    return written


def event_outcomes(event_id):
    return [r for r in store.records(DONE,limit=5000) if r["event"]==event_id]


def summarize(event, keys, *, include_observations=False):
    if not keys:
        return []
    import news_events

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
        if include_observations:
            receipt = row.get("price_receipt")
            if (not row.get("review_eligible") or not receipt or receipt.get("currency") != "USD"
                or news_events.digest(receipt) != row.get("price_receipt_hash")):
                continue
        group = (row["asset"], row["benchmark"], row["horizon"], row["symbol"])
        groups.setdefault(group, []).append(row)
    def nonoverlap(rows):
        selected = []
        for row in sorted(rows, key=lambda x: (x["end"], x["start"], x["uid"])):
            if not selected or row["start"] > selected[-1]["end"]:
                selected.append(row)
        return selected

    summaries = []
    for (k, b, h, s), rows in sorted(groups.items()):
        selected = nonoverlap(rows)
        values = [row["excess"] for row in selected]
        summary = dict(
            asset=k,
            benchmark=b,
            horizon=h,
            symbol=s,
            count=len(values),
            median=median(values) if len(values) >= 5 else None,
        )
        if include_observations:
            summary["observations"] = [
                {key: row.get(key) for key in ("event","start","end","asset_return","benchmark_return","excess","source")}
                for row in selected[-20:]
            ]
        summaries.append(summary)
    return summaries


async def daily(weights, registry, *, public_scope=False):
    """Refresh only eligible held assets with outstanding observations."""
    import asyncio
    import providers

    today = datetime.now(UTC).date()
    pending = store.records(QUEUE, limit=3000)
    done = store.batch(DONE, [r["uid"] + ":60" for r in pending])
    required = set()
    for r in pending:
        if (not public_scope and r["asset"] not in weights) or r["uid"] + ":60" in done:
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
    # Finite budget for opt-in public monitoring. Never add private portfolio IDs.
    deferred = 0
    if public_scope and len(required) > 24:
        # Rotate deterministic daily pages so the same symbols cannot starve the rest.
        ordered = sorted(required)
        offset = (today.toordinal() * 24) % len(ordered)
        required = set((ordered + ordered)[offset:offset+24])
        deferred = len(ordered) - len(required)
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
        status="partial" if failed or deferred else "success",
        deferred=deferred,
        closed=await asyncio.to_thread(settle),
        series=len(required),
        failed=failed,
    )
