"""Bounded deterministic research; no provider calls, trading or model selection."""

import numpy as np
from scipy.optimize import minimize
from scipy.special import xlogy
from scipy.stats import chi2
from sklearn.covariance import LedoitWolf
from quant import covariance_models, historical_tail, validated_panel


def minimum_variance(weights, returns, *, min_weight=0., max_weight=1., max_turnover=None):
    """Long-only convex optimization, turnover is half of gross L1 trades."""
    w, r = validated_panel(weights, returns)
    n = len(w)
    lo, hi = min_weight, max_weight
    if not (0 <= lo <= hi <= 1 and n * lo <= 1 + 1e-10 and n * hi >= 1 - 1e-10):
        raise ValueError("Infeasible weight bounds")
    if max_turnover is not None and not 0 <= max_turnover <= 1:
        raise ValueError("Invalid turnover limit")
    start = np.clip(w, lo, hi)
    remaining = 1 - start.sum()
    room = hi - start if remaining > 0 else start - lo
    if abs(remaining) > 1e-12:
        start += remaining * room / room.sum()
    required = np.abs(start - w).sum() / 2
    if max_turnover is not None and required > max_turnover + 1e-9:
        raise ValueError("Infeasible turnover limit")
    cov = LedoitWolf().fit(r).covariance_
    scale = max(float(np.max(np.diag(cov))), 1e-20)
    c = cov / scale
    eye = np.eye(n)
    # Auxiliary variables z >= |x-w| make the turnover constraint linear.
    constrained = max_turnover is not None
    if constrained:
        initial = np.r_[start, np.abs(start-w)]
        a = np.vstack([np.c_[-eye, eye], np.c_[eye, eye], np.r_[np.zeros(n), -np.ones(n)]])
        b = np.r_[w, -w, 2*max_turnover]
        eq = np.r_[np.ones(n), np.zeros(n)]
    else:
        initial = start
        eq = np.ones(n)
    def objective(x):
        return float(x[:n] @ c @ x[:n])
    def jac(x):
        g = 2*c @ x[:n]
        return np.r_[g, np.zeros(n)] if constrained else g
    constraints = [dict(type="eq",fun=lambda x:eq @ x-1,jac=lambda x:eq)]
    if constrained:
        constraints.append(dict(type="ineq",fun=lambda x:a @ x+b,jac=lambda x:a))
    fit = minimize(objective, initial, jac=jac, method="SLSQP",
                   bounds=[(lo,hi)]*n+([(0.,1.)]*n if constrained else []),
                   constraints=constraints, options={"ftol":1e-12,"maxiter":500})
    target = np.asarray(fit.x[:n])
    turnover = float(np.abs(target-w).sum()/2)
    violation = max(abs(target.sum()-1),float(max(0,lo-target.min(),target.max()-hi)),
                    max(0,turnover-max_turnover) if constrained else 0)
    if (not fit.success or not np.isfinite(target).all() or violation > 1e-7
            or objective(target) > objective(start) + 1e-8):
        raise ValueError("No verified feasible optimum")
    # Avoid numerical negative weights; don't silently change constraint feasibility.
    target = np.clip(target,lo,hi)
    turnover = float(np.abs(target-w).sum()/2)
    before, after = float(w@cov@w), float(target@cov@target)
    cond = float(np.linalg.cond(cov))
    return dict(target=target.tolist(), turnover=turnover, gross_trade_fraction=2*turnover,
                minimum_feasible_turnover=float(required), objective_before=before, objective_after=after,
                in_sample_improvement=after <= before+1e-12, maximum_constraint_violation=float(violation),
                covariance_condition_number=cond if np.isfinite(cond) else None,
                constraints=dict(min_weight=lo,max_weight=hi,max_turnover=max_turnover),
                iterations=int(fit.nit),method="Ledoit-Wolf convex long-only minimum variance")


def _likelihood(hits, total, p):
    return float(xlogy(hits,p)+xlogy(total-hits,1-p))


def coverage_tests(hits, alpha):
    """Kupiec unconditional and Christoffersen independence LR; sparse warnings."""
    h=np.asarray(hits,dtype=bool)
    n=len(h)
    if n < 2 or not 0 < alpha < 1:
        raise ValueError("Insufficient exceedance sequence")
    k=int(h.sum())
    uc=max(0.,2*(_likelihood(k,n,k/n)-_likelihood(k,n,alpha)))
    n00=int((~h[:-1]&~h[1:]).sum())
    n01=int((~h[:-1]&h[1:]).sum())
    n10=int((h[:-1]&~h[1:]).sum())
    n11=int((h[:-1]&h[1:]).sum())
    ind=None
    if n00+n01 and n10+n11:
        common=_likelihood(n01+n11,n-1,(n01+n11)/(n-1))
        separate=_likelihood(n01,n00+n01,n01/(n00+n01))+_likelihood(n11,n10+n11,n11/(n10+n11))
        ind=max(0.,2*(separate-common))
    sparse=min(n*alpha,n*(1-alpha),k,n-k,n00,n01,n10,n11)<5
    return dict(exceedances=k,observations=n,expected_exceedances=n*alpha,rate=k/n,
                kupiec_lr=uc,kupiec_p=float(chi2.sf(uc,1)),independence_lr=ind,
                independence_p=float(chi2.sf(ind,1)) if ind is not None else None,
                conditional_coverage_p=float(chi2.sf(uc+ind,2)) if ind is not None else None,
                transitions=[n00,n01,n10,n11],sparse_asymptotics=bool(sparse),
                interpretation="descriptive asymptotic tests; non-rejection is not proof of calibration")


def risk_backtest(weights, returns, *, window=120, confidence=.95):
    """Rolling one-observation forecasts, strictly prior training, fixed current allocation."""
    w,r=validated_panel(weights,returns)
    if not 60<=window<=2000 or confidence not in (.95,.99):
        raise ValueError("Invalid risk validation parameters")
    minimum_window=1000 if confidence==.99 else 120
    if window<minimum_window or len(r)-window<100:
        return dict(status="insufficient_evidence",required_window=minimum_window,
                    minimum_test_observations=100,available=len(r))
    start=max(window,len(r)-250)
    records=[]
    scores={k:[] for k in ("sample","LW","OAS","EWMA")}
    for i in range(start,len(r)):
        train=r[i-window:i]
        observed=float(r[i]@w)
        tail=historical_tail(train@w,confidence)
        hit=-observed>tail["var"]
        predicted={}
        for name,cov in covariance_models(train).items():
            v=max(float(w@cov@w),1e-12)
            scores[name].append(np.log(v)+observed**2/v)
            predicted[name]=v
        records.append(dict(index=i,train_start=i-window,train_end=i-1,realized_return=observed,
                            var=tail["var"],es=tail["es"],exceeded=hit,predicted_variance=predicted))
    hits=[q["exceeded"] for q in records]
    errors=[-q["realized_return"]-q["es"] for q in records if q["exceeded"]]
    return dict(status="evaluated_not_certified",window=window,confidence=confidence,
                coverage=coverage_tests(hits,1-confidence),
                covariance_qlike={name:float(np.mean(values)) for name,values in scores.items()},
                realized_tail_minus_forecast_es=float(np.mean(errors)) if errors else None,
                records=records,assumptions=["fixed current weights; not reconstructed historical holdings",
                  "one aligned observation ahead; zero-mean squared return proxy for variance; floor 1e-12",
                  "no model picked using evaluation period; ES severity descriptive, not a formal test"])


def optimization_backtest(weights, returns, *, annualization=252, window=120, horizon=21,
                          min_weight=0., max_weight=1., max_turnover=None, cost_bps=None):
    """Walk-forward fixed universe, drifting holdings and explicit gross trading costs."""
    w,r=validated_panel(weights,returns)
    if not 60<=window<=2000 or not 5<=horizon<=63 or annualization not in (252,365):
        raise ValueError("Invalid validation horizons")
    if cost_bps is not None and not 0<=cost_bps<=1000:
        raise ValueError("Invalid cost")
    if len(r)-window<3*horizon:
        return dict(status="insufficient_evidence",minimum_observations=window+3*horizon)
    state={name:w.copy() for name in ("minimum_variance","equal_weight","current_weight")}
    history={name:[] for name in state}
    turnovers={name:0. for name in state}
    windows=[]
    for i in range(window,len(r)-horizon+1,horizon):
        if len(windows)>=12:
            break
        try:
            fit=minimum_variance(state["minimum_variance"],r[i-window:i],min_weight=min_weight,
                                 max_weight=max_weight,max_turnover=max_turnover)
        except ValueError as exc:
            return dict(status="insufficient_evidence",reason=str(exc),completed_windows=len(windows))
        targets={"minimum_variance":np.array(fit["target"]),"equal_weight":np.full(len(w),1/len(w)),"current_weight":w}
        receipt=dict(train_start=i-window,train_end=i-1,test_start=i,test_end=i+horizon-1,strategies={})
        for name,target in targets.items():
            gross=float(np.abs(target-state[name]).sum())
            cost=gross*(cost_bps or 0)/10000
            holdings=target*(1-cost)
            vals=np.r_[1.,((np.cumprod(1+r[i:i+horizon],axis=0))*holdings).sum(axis=1)]
            daily=vals[1:]/vals[:-1]-1
            if not np.isfinite(daily).all() or (daily<=-1).any():
                raise ValueError("Invalid backtest wealth")
            state[name]=holdings*np.prod(1+r[i:i+horizon],axis=0)/vals[-1]
            history[name].extend(daily.tolist())
            turnovers[name]+=gross/2
            receipt["strategies"][name]=dict(target=target.tolist(),turnover=gross/2,cost_fraction=cost,return_fraction=float(vals[-1]-1))
        windows.append(receipt)
    metrics={}
    for name,p in history.items():
        p=np.array(p)
        lg=np.r_[0,np.cumsum(np.log1p(p))]
        metrics[name]=dict(return_fraction=float(np.expm1(lg[-1])),annualized_volatility=float(p.std(ddof=1)*np.sqrt(annualization)),
                           drawdown=float(np.expm1(lg-np.maximum.accumulate(lg)).min()),loss=historical_tail(p),
                           total_one_way_turnover=turnovers[name])
    return dict(status="evaluated_not_certified",window=window,horizon=horizon,windows=windows,metrics=metrics,
                annualization=annualization,cost_bps=cost_bps,cost_basis="gross_no_cost_assumption" if cost_bps is None else "explicit_bps_per_gross_trade",
                assumptions=["same current asset universe and starting weights in every strategy",
                             "rolling prior data only; non-overlapping held-out windows; no survivorship correction",
                             "benchmark strategies unconstrained; comparison not a recommendation"])


def empirical_crps(sample, actual):
    """CRPS = E|X-y| - 0.5 E|X-X'|, evaluated in O(N log N)."""
    x=np.sort(np.asarray(sample,dtype=float))
    if not len(x) or not np.isfinite(x).all() or not np.isfinite(actual):
        raise ValueError("Invalid forecast distribution")
    n=len(x)
    return max(0.,float(np.mean(np.abs(x-actual))-np.dot(2*np.arange(1,n+1)-n-1,x)/n**2))


def simulation_backtest(weights,returns,*,window=120,horizon=20,paths=1000,block=5,seed=42):
    """Nonoverlapping OOS buy/hold distribution against iid resampling benchmark."""
    from quant_lab import block_path_indices
    w,r=validated_panel(weights,returns)
    if not 60<=window<=2000 or horizon not in (1,5,20) or not 1<=block<=20 or not 1000<=paths<=5000:
        raise ValueError("Invalid Monte Carlo validation bounds")
    if len(r)-window<5*horizon:
        return dict(status="insufficient_evidence",minimum_observations=window+5*horizon)
    records=[]
    for i in range(max(window,len(r)-12*horizon),len(r)-horizon+1,horizon):
        train=r[i-window:i]
        test=float(np.prod(1+r[i:i+horizon],axis=0)@w-1)
        rec=dict(train_start=i-window,train_end=i-1,test_start=i,test_end=i+horizon-1,actual=test,models={})
        for name,b in (("moving_block",min(block,horizon)),("iid",1)):
            wealth=np.ones((paths,len(w)))
            for index in block_path_indices(len(train),paths,horizon,b,seed+i):
                wealth*=1+train[index]
            sample=wealth@w-1
            q=np.quantile(sample,[.1,.5,.9])
            residual=test-q
            losses=np.maximum(np.array([.1,.5,.9])*residual,(np.array([.1,.5,.9])-1)*residual)
            rec["models"][name]=dict(percentiles=q.tolist(),pinball=losses.tolist(),crps=empirical_crps(sample,test),
                                     covered=bool(q[0]<=test<=q[2]),width=float(q[2]-q[0]))
        records.append(rec)
    metrics={}
    for name in ("moving_block","iid"):
        rows=[x["models"][name] for x in records]
        metrics[name]=dict(coverage=float(np.mean([x["covered"] for x in rows])),
                           nominal_coverage=.8,mean_interval_width=float(np.mean([x["width"] for x in rows])),
                           mean_crps=float(np.mean([x["crps"] for x in rows])),
                           mean_pinball=np.mean([x["pinball"] for x in rows],axis=0).tolist())
    return dict(status="evaluated_not_certified",windows=records,metrics=metrics,training_window=window,
                horizon=horizon,paths=paths,block=min(block,horizon),seed=seed,
                limitations="Current static universe; no event conditioning; small OOS sample, no model selection, no calibration certification.")


def stress_scenario(weights, exposures, shocks, *, bounds, constraints=None):
    """Explicit local linear factor sensitivity, no estimated probabilities."""
    w=np.asarray(weights,dtype=float)
    e=np.asarray(exposures,dtype=float)
    x=np.asarray(shocks,dtype=float)
    b=np.asarray(bounds,dtype=float)
    if (w.ndim!=1 or not 1<=len(w)<=50 or e.ndim!=2 or e.shape[0]!=len(w) or not 1<=e.shape[1]<=20
            or x.shape!=(e.shape[1],) or b.shape!=(e.shape[1],2) or not all(np.isfinite(a).all() for a in (w,e,x,b))
            or (w<0).any() or abs(w.sum()-1)>1e-8 or (b[:,0]>b[:,1]).any()
            or (x<b[:,0]-1e-8).any() or (x>b[:,1]+1e-8).any()):
        raise ValueError("Invalid explicit stress assumptions")
    if constraints is not None:
        a,c=constraints
        a,c=np.asarray(a,dtype=float),np.asarray(c,dtype=float)
        if (a.ndim!=2 or a.shape[1]!=len(x) or c.shape!=(len(a),) or len(a)>40
                or not np.isfinite(a).all() or not np.isfinite(c).all() or (a@x>c+1e-8).any()):
            raise ValueError("Factor constraints violated")
    asset=e@x
    if not np.isfinite(asset).all() or (asset<=-1).any() or (asset>10).any():
        raise ValueError("Linearized asset return outside supported domain")
    contributions=w*asset
    return dict(status="hypothetical_only",portfolio_return=float(contributions.sum()),
                asset_returns=asset.tolist(),contributions=contributions.tolist(),shocks=x.tolist(),
                method="explicit_linear_factor_sensitivity_v1",
                limitations=["User-supplied factor units, sensitivities and bounds; not estimated from market data.",
                             "First-order simultaneous shocks; no nonlinear repricing, liquidity or path effects.",
                             "No event probabilities or causal claims."])


def reverse_stress(weights,exposures,bounds,scales,target_loss,*,constraints=None):
    """Find the smallest scaled L1 explicit factor shock attaining target loss."""
    from scipy.optimize import linprog
    w,e,b,s=map(lambda v:np.asarray(v,dtype=float),(weights,exposures,bounds,scales))
    if (w.ndim!=1 or not 1<=len(w)<=50 or e.ndim!=2 or e.shape[0]!=len(w) or not 1<=e.shape[1]<=20
            or b.shape!=(e.shape[1],2) or s.shape!=(e.shape[1],) or not all(np.isfinite(a).all() for a in (w,e,b,s))
            or (w<0).any() or abs(w.sum()-1)>1e-8 or (b[:,0]>b[:,1]).any()
            or (s<=0).any() or not 0<target_loss<1):
        raise ValueError("Invalid reverse stress assumptions")
    n=e.shape[1]
    eye=np.eye(n)
    # x <= t, -x <= t; portfolio loss at least target; asset simple returns bounded.
    a=np.vstack([np.c_[eye,-eye],np.c_[-eye,-eye],np.r_[w@e,np.zeros(n)],
                 np.c_[e,np.zeros_like(e)],np.c_[-e,np.zeros_like(e)]])
    c=np.r_[np.zeros(2*n),-target_loss,np.full(len(w),10.),np.full(len(w),.999999)]
    if constraints is not None:
        u,v=map(lambda q:np.asarray(q,dtype=float),constraints)
        if u.ndim!=2 or u.shape[1]!=n or v.shape!=(len(u),) or len(u)>40 or not np.isfinite(u).all() or not np.isfinite(v).all():
            raise ValueError("Invalid factor constraints")
        a=np.vstack([a,np.c_[u,np.zeros_like(u)]])
        c=np.r_[c,v]
    fit=linprog(np.r_[np.zeros(n),1/s],A_ub=a,b_ub=c,bounds=[tuple(z) for z in b]+[(0,None)]*n,method="highs")
    if fit.status==2:
        return dict(status="infeasible",target_loss=target_loss,reason="No scenario within supplied bounds")
    if not fit.success or not np.isfinite(fit.x).all() or (a@fit.x>c+1e-8).any():
        return dict(status="insufficient_evidence",reason="No verified feasible solution")
    result=stress_scenario(w,e,fit.x[:n],bounds=b,constraints=constraints)
    if result["portfolio_return"]>-target_loss+1e-8:
        return dict(status="insufficient_evidence",reason="Target not attained")
    return dict(result,target_loss=target_loss,scaled_l1=float(np.abs(fit.x[:n]/s).sum()),
                method="minimum_scaled_l1_explicit_reverse_stress_v1",
                limitations=result["limitations"]+["Scaled L1 is a user-defined severity objective, not likelihood or distance under a calibrated distribution."])
