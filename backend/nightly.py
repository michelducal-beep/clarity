"""Single-process UTC close jobs. No generation or trading."""

import os
from datetime import datetime, UTC, timedelta
import live_features
import live_profiles
import regimes
import store

JOBS = "live_job_v1"


def alert(category, title, weights, stamp):
    return dict(
        id=category + "-" + stamp[:10],
        category=category,
        title=title,
        source="Clarity",
        symbols=sorted(weights),
        importance=1.0,
        published=stamp,
    )


async def close_jobs(weights, registry, now=None):
    now = now or datetime.now(UTC)
    date_id = str((now - timedelta(hours=23)).date())
    stamp = now.isoformat()
    result = []
    actions = {}
    if os.getenv("LIVE_DAILY_REACTIONS") == "1":
        import observed

        actions["reactions"] = lambda: observed.daily(weights, registry)
    if os.getenv("LIVE_DAILY_ANALYSIS") == "1":
        actions["risk"] = lambda: live_features.analyze(weights, registry)
    if os.getenv("LIVE_DAILY_MACRO") == "1":
        actions["macro"] = regimes.refresh
    if os.getenv("LIVE_DAILY_PROFILES") == "1":
        for key in sorted(weights):
            actions["profile:" + key] = lambda key=key: live_profiles.profile(
                registry[key]
            )
    if os.getenv("LIVE_DAILY_ACTIONS") == "1":
        import actions as corporate

        for key in sorted(weights):
            if registry[key].get("kind") != "crypto":
                actions["events:" + key] = lambda key=key: corporate.refresh(
                    key, registry[key]
                )
    for key, action in actions.items():
        uid = date_id + ":" + key
        prior = store.get_record(JOBS, uid) or {}
        if (
            prior.get("status")
            in ("success", "partial", "insufficient_evidence", "invalid")
            or prior.get("attempts", 0) >= 3
        ):
            continue
        row = dict(
            job=key,
            cycle=date_id,
            started=stamp,
            status="running",
            attempts=prior.get("attempts", 0) + 1,
        )
        store.archive(JOBS, {uid: row})
        try:
            data = await action()
            if key == "reactions":
                row["result"] = data
            row["status"] = data["status"]
            if key == "risk" and data["status"] == "success":
                metrics = data["metrics"]
                state = {
                    k: metrics[k] for k in ("stress_score", "capital_hhi", "volatility")
                }
                previous = store.get_record("daily_risk_v1", "main")
                if previous:
                    for field, threshold, label in [
                        ("volatility", 0.05, "Zmienność roczna"),
                        ("capital_hhi", 0.1, "Koncentracja HHI"),
                        ("stress_score", 15, "Stres cenowy"),
                    ]:
                        a, b = previous["values"][field], state[field]
                        if a is not None and b is not None and b - a >= threshold:
                            result.append(
                                alert(
                                    field,
                                    f"{label} · wzrost z {a:.3f} do {b:.3f}",
                                    weights,
                                    stamp,
                                )
                            )
                store.archive("daily_risk_v1", {"main": dict(values=state, at=stamp)})
        except Exception:
            row["status"] = "failed"
        row["finished"] = datetime.now(UTC).isoformat()
        store.archive(JOBS, {uid: row})
    return result
