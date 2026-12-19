import numpy as np
from datetime import date


def aligned_returns(series, as_of=None):
    """Adjusted total-return prices converted to a common currency by the caller."""
    if not series:
        raise ValueError("No price series")
    calendar = []
    for rows in series.values():
        days = set()
        for d in rows:
            if date.fromisoformat(d).isoformat() != d:
                raise ValueError("Use ISO dates")
            if as_of is None or d <= as_of:
                days.add(d)
        calendar.append(days)
    dates = sorted(set.intersection(*calendar))
    if len(dates) < 31:
        raise ValueError("Insufficient common dates")
    raw = [[s[d] for s in series.values()] for d in dates]
    if any(isinstance(v,(bool,np.bool_)) for row in raw for v in row):
        raise ValueError("Boolean price is invalid")
    prices = np.asarray(raw, dtype=float)
    if not np.isfinite(prices).all() or (prices <= 0).any():
        raise ValueError("Invalid adjusted prices")
    gaps = np.diff([date.fromisoformat(d).toordinal() for d in dates])
    if np.median(gaps) > 3:
        raise ValueError("Expected daily data")
    with np.errstate(over="ignore"):
        r = prices[1:] / prices[:-1] - 1
    if not np.isfinite(r).all() or (r <= -1).any():
        raise ValueError("Invalid returns")
    quality = {
        "removed_dates": len(set.union(*calendar)) - len(dates),
        "gaps_over_week": int(sum(gaps > 7)),
        "largest_gap": int(max(gaps)),
        "interval_days_min": int(min(gaps)),
        "interval_days_median": float(np.median(gaps)),
        "elapsed_calendar_days": int(sum(gaps)),
        "intervals_over_one_day": int(sum(gaps > 1)),
        "moves_over_30pct": int((np.abs(r) > 0.30).sum()),
    }
    return {
        "assets": list(series),
        "dates": dates[1:],
        "start": dates[0],
        "returns": r.tolist(),
        "quality": quality,
    }
