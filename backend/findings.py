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
    # Commit each batch against the same locked set of revision heads.
    # A clock tick can be shared by multiple revisions (notably on Windows),
    # and wall clocks can move backwards. Never reuse an archive UID or
    # permit a later revision to sort before an earlier one.
    with store.database(serialized=True) as sql:
        heads = {group:json.loads(prior) for group,prior in sql(
            "SELECT uid,payload FROM archive WHERE kind=?", ("finding_heads",)
        ).fetchall()}
        updates = {group: row for group,row in updates.items()
                   if heads.get(group,{}).get("revision") != row["revision"]}
        for group, row in heads.items():
            if group not in active and not row.get("withdrawn"):
                updates[group] = dict(group=group, withdrawn=True, revision=None)
        if not updates:
            return 0
        stamp = datetime.now(UTC)
        if heads:
            last = max(datetime.fromisoformat(row["available"]) for row in heads.values())
            stamp = max(stamp, last + timedelta(microseconds=1))
        for row in updates.values():
            row["available"] = stamp.isoformat(timespec="microseconds")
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
        if group not in latest or datetime.fromisoformat(item["available"]) > datetime.fromisoformat(latest[group]["available"]):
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
