"""Research baseline: relative price stress, not investor sentiment or a forecast."""
import math
from statistics import stdev


def price_stress(closes):
    """Chronologically ordered, equally spaced adjusted closes in one currency.

    Caller must validate dates, gaps, currency and corporate actions.
    Percentile reference excludes the current observation.
    """
    prices = [float(p) for p in closes]
    if any(not math.isfinite(p) or p <= 0 for p in prices):
        raise ValueError("Invalid close")
    if len(prices) < 273:
        return {"status": "insufficient_history", "score": None, "required": 273}
    return evaluate_features(price_features(prices))


def price_features(prices):
    returns = [math.log(b / a) for a, b in zip(prices, prices[1:])]
    features = []
    for i in range(20, len(prices)):
        window = prices[i-20:i+1]
        features.append((
            stdev(returns[i-20:i]),
            max(0.0, 1 - prices[i] / max(window)),
            max(0.0, -sum(returns[i-5:i])),
        ))
    return features


def evaluate_features(features):
    if len(features) < 253:
        raise ValueError("Insufficient reference observations")
    reference = features[-253:-1]
    current = features[-1]
    names = ("volatility_20", "drawdown_20", "loss_5")
    percentiles = {}
    for j, name in enumerate(names):
        x = current[j]
        percentiles[name] = 100 * sum(
            (v[j] < x) + 0.5 * (v[j] == x) for v in reference
        ) / len(reference)
    return {
        "status": "descriptive_only",
        "score": round(sum(percentiles.values()) / 3, 1),
        "components": {k: round(v, 1) for k, v in percentiles.items()},
        "reference_observations": len(reference),
        "method": "price_stress_percentile_v1",
        "limitations": [
            "Equal weights are a research assumption, not calibrated.",
            "Measures relative price stress, not observed investor fear.",
            "Overlapping windows are not independent observations.",
        ],
    }
