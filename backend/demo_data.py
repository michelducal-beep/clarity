import numpy as np
ASSETS=["NVDA","SPY","GLD","BTC","VWCE","AAPL"]
def demo_returns():
    rng=np.random.default_rng(42)
    factors=rng.normal(0,.01,(504,3))
    loadings=np.array([[1.4,.4,0],[1,.1,0],[.05,0,.8],[.8,1.8,0],[.9,.1,.1],[1.2,.3,0]])
    return factors@loadings.T+rng.normal(0,.005,(504,6))
def select_returns(ids):
    if len(set(ids))!=len(ids) or not all(i in ASSETS for i in ids): raise ValueError("Unknown or duplicate demo asset")
    return demo_returns()[:,[ASSETS.index(i) for i in ids]]
