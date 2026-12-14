from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import numpy as np

app = FastAPI(title="Clarity Demo API", version="0.1.0")

class RiskRequest(BaseModel):
    weights: list[float] = Field(min_length=1, max_length=100)
    returns: list[list[float]] = Field(min_length=30, max_length=5000)

@app.get("/health")
def health():
    return {"status": "ok", "mode": "demo"}

@app.post("/risk")
def risk(req: RiskRequest):
    try:
        w = np.asarray(req.weights, dtype=float)
        r = np.asarray(req.returns, dtype=float)
    except ValueError:
        raise HTTPException(422, "Returns must be rectangular")
    if r.ndim != 2 or r.shape[1] != len(w) or not np.isfinite(r).all() or not np.isfinite(w).all() or (w < 0).any() or not np.isclose(w.sum(), 1, atol=1e-8):
        raise HTTPException(422, "Invalid aligned daily returns or long-only weights")
    cov = np.atleast_2d(np.cov(r, rowvar=False, ddof=1)) * 252
    variance = float(w @ cov @ w)
    vol = float(np.sqrt(max(variance, 0)))
    contribution = (w * (cov @ w) / vol).tolist() if vol > 0 else None
    std = np.sqrt(np.diag(cov))
    corr = [[float(np.clip(cov[i,j]/(std[i]*std[j]),-1,1)) if std[i]*std[j]>0 else None for j in range(len(w))] for i in range(len(w))]
    return {"annualized_volatility": vol, "risk_contribution": contribution, "correlation": corr, "effective_positions_hhi": float(1/(w@w)), "observations": len(r), "method": "sample covariance, 252 trading days"}
