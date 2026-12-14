import numpy as np
from quant import analyze, simulate, bootstrap
from impact import historical_analogues

def test_risk():
    r=np.random.default_rng(42).normal(0,.01,(100,2))
    a=analyze([.5,.5],r)
    assert np.isclose(sum(a["risk_contribution"]),a["volatility"])
    assert a["effective_positions"]==2
    assert np.isclose(a["pearson"][0][0],1)
    assert simulate([.5,.5],r,r[:,0],.1)["after"]["observations"]==100
    assert len(bootstrap([.5,.5],r,1000,days=10,paths=20)["quantiles"][0])==10

def test_abstain():
    assert historical_analogues([],"rates","SPY","1d","2026-01-01")["estimate"] is None
