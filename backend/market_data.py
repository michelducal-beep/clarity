import numpy as np
from datetime import date

def aligned_returns(series):
    """Input: asset -> date -> adjusted close, already converted to common currency."""
    if not series: raise ValueError("No price series")
    dates=sorted(set.intersection(*(set(s) for s in series.values())))
    if len(dates)<31: raise ValueError("Insufficient common dates")
    for d in dates: date.fromisoformat(d)
    prices=np.asarray([[s[d] for s in series.values()] for d in dates],dtype=float)
    if not np.isfinite(prices).all() or (prices<=0).any(): raise ValueError("Invalid adjusted prices")
    return {"assets":list(series),"dates":dates[1:],"returns":(prices[1:]/prices[:-1]-1).tolist()}
