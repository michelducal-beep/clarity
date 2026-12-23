"""Descriptive research context; caller validates adjusted USD price history."""
from datetime import date
from market_stress import price_stress
from stress_analogues import stress_analogues


def build_stress_context(symbol, rows):
    ordered = sorted(rows, key=lambda row: row["date"])
    dates = [date.fromisoformat(row["date"]) for row in ordered]
    if len(set(dates)) != len(dates):
        raise ValueError("Duplicate observation dates")
    if dates and dates[-1] > date.today():
        raise ValueError("Future observation")
    closes = [float(row["adjusted_close"]) for row in ordered]
    stress = price_stress(closes)
    analogues = {}
    for horizon in (5, 20, 60):
        result = stress_analogues(closes, horizon)
        result.pop("matches", None)
        analogues[str(horizon)] = result
    return {
        "symbol": symbol,
        "observations": len(closes),
        "first_date": dates[0].isoformat() if dates else None,
        "last_date": dates[-1].isoformat() if dates else None,
        "price_stress": stress,
        "historical_reactions": analogues,
        "market_sentiment": None,
        "limitations": [
            "Calendar completeness and currency require upstream validation.",
            "Horizons count observations, not calendar days.",
            "No calibrated probability or expected future return.",
            "Price stress is not a measure of observed investor sentiment.",
        ],
    }
