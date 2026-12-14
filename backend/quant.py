import numpy as np
from sklearn.covariance import LedoitWolf
from scipy.stats import spearmanr, rankdata

def analyze(weights, returns):
    w=np.asarray(weights,dtype=float); r=np.asarray(returns,dtype=float)
    if w.ndim!=1 or r.ndim!=2 or r.shape[1]!=len(w) or len(r)<30 or not np.isfinite(r).all() or not np.isfinite(w).all() or (w<0).any() or not np.isclose(w.sum(),1,atol=1e-8):
        raise ValueError("Invalid aligned returns or weights")
    cov=LedoitWolf().fit(r).covariance_*252
    vol=float(np.sqrt(max(w@cov@w,0)))
    sd=np.sqrt(np.diag(cov))
    def corr(x):
        c=np.atleast_2d(np.cov(x,rowvar=False))
        d=np.sqrt(np.diag(c))
        return [[float(np.clip(c[i,j]/(d[i]*d[j]),-1,1)) if d[i]*d[j]>0 else None for j in range(len(w))] for i in range(len(w))]
    return dict(volatility=vol, risk_contribution=(w*(cov@w)/vol).tolist() if vol else None, diversification_ratio=float(w@sd/vol) if vol else None, effective_positions=float(1/(w@w)), pearson=corr(r), spearman=corr(rankdata(r,axis=0)), rolling={str(n):corr(r[-n:]) for n in (30,90,252) if len(r)>=n}, observations=len(r), method="Ledoit-Wolf; annualization 252")

def simulate(weights, returns, new_returns, allocation):
    if not 0<=allocation<=1: raise ValueError("Invalid allocation")
    r=np.asarray(returns); n=np.asarray(new_returns)
    if n.ndim!=1 or len(n)!=len(r): raise ValueError("Align dates first")
    return {"before":analyze(weights,r),"after":analyze(np.r_[np.asarray(weights)*(1-allocation),allocation],np.column_stack([r,n]))}

def bootstrap(weights, returns, initial, days=252, paths=1000, block=20, seed=42):
    analyze(weights,returns)
    if not 0<initial<=1e12 or not 1<=days<=2520 or not 1<=paths<=5000 or not 1<=block<=len(returns): raise ValueError("Invalid simulation bounds")
    p=np.asarray(returns)@np.asarray(weights)
    if (p<=-1).any(): raise ValueError("Invalid simple returns")
    rng=np.random.default_rng(seed)
    starts=rng.integers(0,len(p)-block+1,size=(paths,(days+block-1)//block))
    sample=p[starts[:,:,None]+np.arange(block)].reshape(paths,-1)[:,:days]
    values=initial*np.exp(np.cumsum(np.log1p(sample),axis=1))
    return {"days":days,"quantiles":np.quantile(values,[.1,.5,.9],axis=0).tolist(),"method":"historical block bootstrap; not a forecast"}
