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


from quant import analyze, simulate, bootstrap
from providers import eod_history, news, local_ai, IntegrationUnavailable
from datetime import date

class SimulationRequest(RiskRequest):
    new_returns: list[float] = Field(max_length=5000)
    allocation: float = Field(ge=0, le=1)

class FutureRequest(RiskRequest):
    initial: float = Field(gt=0, le=1e12)
    days: int = Field(default=252, ge=1, le=2520)
    paths: int = Field(default=1000, ge=1, le=5000)

def calculate(fn, *args):
    try: return fn(*args)
    except ValueError as exc: raise HTTPException(422, str(exc))

@app.post("/risk/advanced")
def advanced(req: RiskRequest):
    return calculate(analyze, req.weights, req.returns)

@app.post("/simulate")
def simulation(req: SimulationRequest):
    return calculate(simulate, req.weights, req.returns, req.new_returns, req.allocation)

@app.post("/future")
def future(req: FutureRequest):
    return calculate(bootstrap, req.weights, req.returns, req.initial, req.days, req.paths)

@app.get("/market/history/{symbol}")
async def history(symbol: str, start: date, end: date):
    if start>end: raise HTTPException(422,"Invalid date range")
    try: return await eod_history(symbol,str(start),str(end))
    except IntegrationUnavailable as exc: raise HTTPException(503,str(exc))
    except ValueError as exc: raise HTTPException(422,str(exc))

@app.get("/news")
async def news_feed():
    try: return await news()
    except IntegrationUnavailable as exc: raise HTTPException(503,str(exc))

class Article(BaseModel):
    text: str = Field(min_length=1,max_length=16000)

@app.post("/news/extract")
async def extract(article: Article):
    import json
    try:
        result=json.loads(await local_ai(article.text))
        if not isinstance(result,dict): raise ValueError("Invalid model output")
        return {"status":"unverified_extraction","result":result}
    except IntegrationUnavailable as exc: raise HTTPException(503,str(exc))
    except ValueError: raise HTTPException(502,"Invalid model output")

from demo_data import select_returns
class DemoPortfolio(BaseModel):
    assets: list[str] = Field(min_length=1,max_length=6)
    weights: list[float] = Field(min_length=1,max_length=6)
@app.post("/demo/risk")
def demo_risk(req: DemoPortfolio):
    try:
        return {"source":"synthetic","result":analyze(req.weights,select_returns(req.assets))}
    except ValueError as exc: raise HTTPException(422,str(exc))
