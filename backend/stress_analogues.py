"""Research-only historical analogues; no calibrated forecast."""
import math
from statistics import mean, median
from market_stress import price_stress, price_features, evaluate_features


def stress_analogues(closes, horizon=5, tolerance=10):
    if horizon not in (5, 20, 60) or not 0 <= tolerance <= 25:
        raise ValueError("Invalid research parameters")
    prices = [float(p) for p in closes]
    current = price_stress(prices)
    if current["score"] is None:
        return {"status": "insufficient_history", "count": 0}
    features = price_features(prices)
    matches = []
    # Latest eligible outcome ends before the current observation.
    i = len(prices) - horizon - 2
    while i >= 272:
        past = evaluate_features(features[i-272:i-19])
        distance = abs(past["score"] - current["score"])
        if distance <= tolerance:
            matches.append({
                "index": i,
                "distance": distance,
                "return_pct": 100 * (prices[i+horizon] / prices[i] - 1),
            })
            i -= horizon + 1
        else:
            i -= 1
    result = {"status": "insufficient_sample", "count": len(matches),
              "horizon": horizon, "current_stress": current["score"]}
    if len(matches) >= 10:
        values = [m["return_pct"] for m in matches]
        result.update(status="descriptive_only", mean_pct=mean(values),
                      median_pct=median(values), min_pct=min(values),
                      max_pct=max(values), matches=matches,
                      limitations=["Similarity uses price stress only.",
                                   "Non-overlapping outcome windows do not ensure independence.",
                                   "Historical returns are not forecasts."])
    return result
