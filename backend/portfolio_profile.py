"""Private, request-scoped USD profile. Never persist in public news records."""

from collections import defaultdict
from math import fsum

import knowledge
from news_events import digest

VERSION = "portfolio-profile-v1"
DIMENSIONS = ("kind", "sector", "industry", "country", "currency")


def build(registry, positions, weights, snapshot_id, demo=False):
    """Listing attributes are not revenue exposures. Missing prices invalidate all weights."""
    ids = sorted(positions)
    valid = (
        bool(ids)
        and set(ids) == set(weights)
        and all(0 < w <= 1 for w in weights.values())
    )
    valid = valid and abs(fsum(weights.values()) - 1) < 1e-8
    funds = {key for key in ids if registry.get(key, {}).get("kind") == "etf"}
    latest = (
        {
            r["fund"]: r
            for r in knowledge.compositions(knowledge.now())
            if r["fund"] in funds
        }
        if funds
        else {}
    )
    rows = []
    for key in ids:
        meta = registry.get(key, {})
        row = dict(
            asset_id=key,
            ticker=meta.get("ticker"),
            name=meta.get("name"),
            weight=weights[key] if valid else None,
            **{field: meta.get(field) or None for field in DIMENSIONS},
        )
        if key in funds:
            record = latest.get(key)
            row["composition"] = (
                None
                if not record
                else {
                    "observed_at": record["observed_at"],
                    "effective_at": knowledge.effective(record).isoformat(),
                    "coverage": min(1.0, fsum(record["weights"].values())),
                    "input_id": digest(record),
                    "partial": record.get("partial", False),
                }
            )
        rows.append(row)
    allocations = {}
    if valid:
        for field in DIMENSIONS:
            grouped = defaultdict(float)
            for row in rows:
                grouped[row[field] or "unknown"] += row["weight"]
            allocations[field] = dict(grouped)
    result = {
        "version": VERSION,
        "snapshot_id": None if demo else snapshot_id,
        "basis": "illustrative_example" if demo else "invested_usd_ex_cash",
        "status": "valued" if valid else "unvalued" if ids else "empty",
        "positions": rows,
        "listing_allocations": allocations,
        "capital_hhi": fsum(w * w for w in weights.values()) if valid else None,
        "evidence": "registry_attributes_and_user_attested_compositions",
        "limitations": [
            "No inferred revenue geography, FX sensitivity or factor loadings",
            "Current fund coverage differs from composition known at publication",
        ],
    }
    return dict(result, profile_id=digest(result))


def attribution(direct, lookthrough, linked, coverage):
    """Do not treat a graph confidence, propagation weight or entire fund as issuer ownership."""
    valued = linked is not None
    return {
        "version": "capital-attribution-v1",
        "unit": "invested_fraction",
        "linked_positions": linked,
        "direct": direct,
        "via_funds": lookthrough,
        "identified": fsum([direct, lookthrough]) if valued else None,
        "incomplete_funds": sorted(
            k for k, v in coverage.items() if v is None or v < 1 - 1e-6
        ),
        "expected_return": None,
        "event_probability": None,
    }
