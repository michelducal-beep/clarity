import numpy as np


def historical_analogues(events, event_type, asset, horizon, as_of):
    # Caller supplies verified, benchmark-adjusted returns and point-in-time dates.
    matches = [
        e
        for e in events
        if e["type"] == event_type
        and e["asset"] == asset
        and e["horizon"] == horizon
        and e["outcome_date"] < as_of
    ]
    values = np.asarray([e["abnormal_return"] for e in matches], dtype=float)
    if len(values) < 10 or not np.isfinite(values).all():
        return {
            "status": "insufficient_evidence",
            "count": len(values),
            "estimate": None,
        }
    return {
        "status": "descriptive_only",
        "count": len(values),
        "median": float(np.median(values)),
        "mean": float(values.mean()),
        "range_10_90": np.quantile(values, [0.1, 0.9]).tolist(),
        "warning": "Historical sample, not calibrated forecast or causal estimate",
    }


def map_assets(mentioned, edges):
    # Only explicit verified direct links, no causal inference from correlations.
    result = {a: {"kind": "direct", "evidence": "article mention"} for a in mentioned}
    for edge in edges:
        if (
            edge.get("verified")
            and edge.get("source") in mentioned
            and edge.get("evidence")
            and edge["target"] not in result
        ):
            result[edge["target"]] = {
                "kind": "indirect",
                "evidence": edge["evidence"],
                "relationship": edge["relationship"],
            }
    return result


def event_study(series, benchmark, indices, horizon=5):
    """Measured from the first close after the event. Reserve last 20% for validation."""
    split = int(0.8 * len(series))
    samples = []
    holdout = []
    for i in sorted(set(indices)):
        if i < 0 or i + horizon > len(series) or i < split < i + horizon:
            continue
        outcome = float(
            np.prod(1 + series[i : i + horizon])
            - np.prod(1 + benchmark[i : i + horizon])
        )
        (samples if i + horizon <= split else holdout).append(outcome)
    result = {
        "count": len(samples),
        "holdout": len(holdout),
        "status": "insufficient_evidence",
    }
    if len(samples) >= 10:
        median = float(np.median(samples))
        result.update(
            status="descriptive_only",
            median=median,
            range_10_90=np.quantile(samples, [0.1, 0.9]).tolist(),
        )
        if holdout:
            result.update(
                mae=float(np.mean(np.abs(np.array(holdout) - median))),
                baseline_mae=float(np.mean(np.abs(holdout))),
            )
    return result
