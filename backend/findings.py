"""Versioned descriptive facts derived only from verified observations."""

import hashlib, json, statistics
from collections import defaultdict
from datetime import datetime, UTC, timedelta
import store

ARCHIVE = "research_findings_v1"


def digest(data):
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def compile_rows(rows):
    groups = defaultdict(list)
    for row in rows:
        if row.verified and row.quality > 0:
            groups[(*row.group(), row.regime)].append(row)
    stamp = datetime.now(UTC)
    updates = {}
    active = set()
    for key, sample in groups.items():
        category, asset, benchmark, currency, horizon, regime = key
        unique = {}
        last = None
        for row in sorted(sample, key=lambda x: (x.entry, -x.quality, x.uid())):
            if last is not None and row.entry <= last:
                continue
            unique[row.uid()] = row
            last = row.outcome
        if len(unique) < 10:
            continue
        values = [x.excess for x in unique.values()]
        revision = digest([r.model_dump(mode="json") for r in unique.values()])
        group = digest(key)
        active.add(group)
        latest = store.get_record("finding_heads", group)
        if latest and latest["revision"] == revision:
            continue
        item = dict(
            group=group,
            revision=revision,
            category=category,
            asset=asset,
            benchmark=benchmark,
            currency=currency,
            horizon=horizon,
            regime=regime,
            method="nonoverlap_excess_v1",
            available=stamp.isoformat(),
            end=last.isoformat(),
            start=min(r.entry for r in unique.values()).isoformat(),
            sample=len(values),
            excluded=len(sample) - len(values),
            quality=statistics.mean(r.quality for r in unique.values()),
            sources=sorted({r.source for r in unique.values()}),
            evidence=list(unique),
            median=statistics.median(values),
            mean=statistics.mean(values),
            sd=statistics.stdev(values),
            unit="excess_return_fraction",
            limits=["selection_bias", "not_causal", "not_forecast"],
        )
        updates[group] = item
    with store.database() as sql:
        for group, prior in sql(
            "SELECT uid,payload FROM archive WHERE kind=?", ("finding_heads",)
        ).fetchall():
            row = json.loads(prior)
            if (
                group not in updates
                and not row.get("withdrawn")
                and group not in active
            ):
                updates[group] = dict(
                    group=group,
                    withdrawn=True,
                    available=stamp.isoformat(),
                    revision=None,
                )
        store.archive_in(sql, "finding_heads", updates)
        store.archive_in(
            sql, ARCHIVE, {k + ":" + r["available"]: r for k, r in updates.items()}
        )
    return len(updates)


def retrieve(at, assets=None, category=None, regime=None, quality=0, q="", limit=10):
    latest = {}
    for item in store.records(ARCHIVE):
        group = item["group"]
        if datetime.fromisoformat(item["available"]) > at:
            continue
        if group not in latest or item["available"] > latest[group]["available"]:
            latest[group] = item
    hits = []
    for row in latest.values():
        if row.get("withdrawn") or row["quality"] < quality:
            continue
        if assets is not None and row["asset"] not in assets:
            continue
        if category and row["category"] != category:
            continue
        if regime and row["regime"] != regime:
            continue
        if (
            q.casefold()
            not in " ".join(
                str(row[k])
                for k in ("asset", "category", "benchmark", "regime", "sources")
            ).casefold()
        ):
            continue
        hits.append(
            dict(
                row, stale=at - datetime.fromisoformat(row["end"]) > timedelta(days=365)
            )
        )
    return sorted(
        hits, key=lambda r: (r["stale"], -r["quality"], -r["sample"], r["group"])
    )[:limit]
