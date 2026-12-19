"""Controlled validation, not empirical market or LLM benchmarks."""
import numpy as np
import pytest
from sklearn.covariance import LedoitWolf
from quant_validation import minimum_variance, coverage_tests, risk_backtest, optimization_backtest
from quant_lab import RiskValidation, risk_validation, OptimizationValidation, optimization_validation


def panel(n=300):
    return np.random.default_rng(42).normal(0,[.025,.008,.015],(n,3))


def test_unconstrained_analytic_two_asset_optimum():
    r=panel()[:,:2]
    c=LedoitWolf().fit(r).covariance_
    expected=(c[1,1]-c[0,1])/(c[0,0]+c[1,1]-2*c[0,1])
    fit=minimum_variance([.5,.5],r)
    assert fit["target"]==pytest.approx([expected,1-expected],abs=1e-6)
    assert fit["in_sample_improvement"]
    assert fit["gross_trade_fraction"]==pytest.approx(2*fit["turnover"])


def test_weight_bounds_turnover_and_infeasible():
    r=panel()[:,:2]
    fit=minimum_variance([.5,.5],r,max_weight=.6,max_turnover=.08)
    assert fit["target"]==pytest.approx([.42,.58],abs=1e-6)
    with pytest.raises(ValueError,match="Infeasible"):
        minimum_variance([.9,.1],r,max_weight=.6,max_turnover=.2)
    with pytest.raises(ValueError,match="Infeasible"):
        minimum_variance([.5,.5],r,max_weight=.4)
    changed=minimum_variance([0,1],r,max_weight=.5)
    assert not changed["in_sample_improvement"]
    assert changed["target"]==pytest.approx([.5,.5])


def test_permutation_and_singular_covariance():
    r=panel()
    w=[.2,.3,.5]
    fit=minimum_variance(w,r,max_weight=.7,max_turnover=.2)
    rev=minimum_variance(w[::-1],r[:,::-1],max_weight=.7,max_turnover=.2)
    assert fit["target"]==pytest.approx(rev["target"][::-1],abs=1e-6)
    zero=minimum_variance(w,np.zeros_like(r),max_turnover=0)
    assert zero["target"]==pytest.approx(w)
    assert zero["covariance_condition_number"] is None


def test_kupiec_reference_and_clustering():
    spaced=np.tile([1]+[0]*19,10)
    clumped=np.r_[np.ones(10),np.zeros(190)]
    a,b=coverage_tests(spaced,.05),coverage_tests(clumped,.05)
    assert a["kupiec_lr"]==pytest.approx(0,abs=1e-12)
    assert a["kupiec_p"]==pytest.approx(1)
    assert b["kupiec_lr"]==pytest.approx(0,abs=1e-12)
    assert b["independence_lr"]>a["independence_lr"]
    assert coverage_tests(np.zeros(200),.05)["independence_p"] is None


def test_risk_validation_uses_only_previous_returns():
    r=panel()
    w=[.2,.3,.5]
    baseline=risk_backtest(w,r)
    changed=r.copy(); changed[151:]*=2
    new=risk_backtest(w,changed)
    assert baseline["records"][:31]==new["records"][:31]
    assert baseline["records"][31]["predicted_variance"]==new["records"][31]["predicted_variance"]
    assert baseline["records"][31]["realized_return"]!=new["records"][31]["realized_return"]
    assert baseline["coverage"]["observations"]==180
    assert risk_backtest(w,r,confidence=.99)["status"]=="insufficient_evidence"
    assert risk_validation(RiskValidation(weights=w,returns=r.tolist()))["status"]=="evaluated_not_certified"


def test_walk_forward_no_future_and_explicit_costs():
    r=panel()
    w=[.2,.3,.5]
    gross=optimization_backtest(w,r)
    net=optimization_backtest(w,r,cost_bps=20)
    assert len(gross["windows"])==8
    for name in gross["metrics"]:
        assert net["metrics"][name]["return_fraction"]<=gross["metrics"][name]["return_fraction"]
    changed=r.copy(); changed[141:]*=3
    new=optimization_backtest(w,changed)
    assert gross["windows"][0]==new["windows"][0]
    assert gross["windows"][1]["strategies"]["minimum_variance"]["target"]==pytest.approx(new["windows"][1]["strategies"]["minimum_variance"]["target"])
    assert gross["windows"][0]["train_end"]+1==gross["windows"][0]["test_start"]
    assert optimization_validation(OptimizationValidation(weights=w,returns=r[:120].tolist()))["status"]=="insufficient_evidence"


@pytest.mark.parametrize("scale", [.002,.015,.07])
@pytest.mark.parametrize("n", [60,61,97,100,121])
@pytest.mark.parametrize("confidence", [.9,.95,.975,.99,.995])
@pytest.mark.parametrize("seed", [43,97])
def test_tail_reference_grid(scale,n,confidence,seed):
    """150 independent input cases against integration of the empirical quantile function."""
    from quant import historical_tail
    import math
    losses=np.sort(-np.random.default_rng(seed).uniform(-scale,scale,n))[::-1]
    mass=n*(1-confidence)
    ref=math.fsum(float(loss)*max(0,min(1,mass-i)) for i,loss in enumerate(losses))/mass
    result=historical_tail(-losses,confidence)
    assert result["es"]==pytest.approx(ref,abs=1e-12)
    assert result["var"]==pytest.approx(losses[math.ceil(round(mass,10))-1],abs=1e-12)


def test_dcf_constant_cash_flow_and_missing_assumptions():
    from finrobot_valuation import evaluate
    a=dict(revenue_base=100,revenue_growth_rates=[0,0,0],ebitda_margin=.2,capex_pct_revenue=.04,
           nwc_pct_revenue=0,da_pct_revenue=.04,tax_rate=.25,risk_free_rate=.04,beta=1,
           equity_risk_premium=.06,cost_of_debt=.05,debt_ratio=0,terminal_growth_rate=0,
           shares_outstanding=10,net_debt=20)
    v=evaluate("dcf",a)
    # 100 * (.2-.04) * .75 = 12 FCF; 12/.10 = EV 120; equity=100.
    assert v["result"]["implied_price"]==pytest.approx(10)
    assert v["sensitivity"]["implied_prices"][1][0]==pytest.approx(10)
    for field in ("da_pct_revenue","tax_rate"):
        with pytest.raises(ValueError):
            evaluate("dcf",{k:x for k,x in a.items() if k!=field})
    with pytest.raises(ValueError):
        evaluate("dcf",dict(a,currency="EUR"))
    with pytest.raises(ValueError):
        evaluate("dcf",dict(a,typo=4))


def test_ddm_gordon_reference_and_overflow_guard():
    from finrobot_valuation import evaluate
    a=dict(dividend_per_share=2,dividend_growth_rates=[0,0,0],payout_ratio=.5,
           risk_free_rate=.04,beta=1,equity_risk_premium=.06,terminal_growth_rate=0,
           shares_outstanding=100,current_price=25)
    v=evaluate("ddm",a)
    assert v["result"]["equity_value_per_share"]==pytest.approx(20)
    assert v["sensitivity"]["implied_prices"][1][0]==pytest.approx(20)
    with pytest.raises(ValueError):
        evaluate("ddm",dict(a,payout_ratio=0))
    with pytest.raises(ValueError):
        evaluate("ddm",dict(a,dividend_growth_rates=[]))


def test_mc_crps_reference_and_constant_return():
    from quant_validation import empirical_crps,simulation_backtest
    x=np.array([0.,1.,3.,5.])
    y=2.
    expected=np.abs(x-y).mean()-.5*np.abs(x[:,None]-x).mean()
    assert empirical_crps(x,y)==pytest.approx(expected)
    ret=np.full((225,1),.01)
    out=simulation_backtest([1],ret,window=120,horizon=20)
    exact=1.01**20-1
    assert out["status"]=="evaluated_not_certified"
    for row in out["windows"]:
        assert row["actual"]==pytest.approx(exact)
        for model in row["models"].values():
            assert model["percentiles"]==pytest.approx([exact]*3)
            assert model["crps"]==pytest.approx(0,abs=1e-12)


def test_mc_no_future_leakage_and_iid_equivalence():
    from quant_validation import simulation_backtest
    r=panel(150); w=[.2,.3,.5]
    a=simulation_backtest(w,r,window=120,horizon=5,block=1)
    r[125:]*=2
    b=simulation_backtest(w,r,window=120,horizon=5,block=1)
    assert a["windows"][0]==b["windows"][0]
    assert a["windows"][1]["models"]["iid"]==a["windows"][1]["models"]["moving_block"]


def test_quantitative_acceptance_refuses_unconfigured_model(monkeypatch):
    import asyncio
    import quantitative_acceptance as qa
    monkeypatch.delenv("OLLAMA_MODEL",raising=False)
    result=asyncio.run(qa.model_examples())
    assert result==dict(status="blocked",reason="Configured local Qwen3 8B required",evaluated=0,target_cases=50)
    report=qa.controlled()
    assert report["results"]["risk"]["test_records"]==245
    assert report["results"]["optimization_gross"]["test_windows"]==11
    assert report["results"]["simulation"]["test_windows"]==12


def test_explicit_and_reverse_factor_stress():
    from quant_validation import stress_scenario,reverse_stress
    w=[.5,.5]; e=[[1,0],[0,2]]; b=[[-.2,0],[-.06,0]]
    forward=stress_scenario(w,e,[-.08,-.06],bounds=b)
    assert forward["asset_returns"]==pytest.approx([-.08,-.12])
    assert forward["contributions"]==pytest.approx([-.04,-.06])
    assert forward["portfolio_return"]==pytest.approx(-.1)
    reverse=reverse_stress(w,e,b,[.1,.1],.1)
    assert reverse["shocks"]==pytest.approx([-.08,-.06])
    assert reverse["scaled_l1"]==pytest.approx(1.4)
    assert reverse_stress(w,e,b,[.1,.1],.2)["status"]=="infeasible"
    constrained=reverse_stress(w,e,b,[.1,.1],.1,constraints=([[1,-1]],[0]))
    assert constrained["portfolio_return"]==pytest.approx(-.1)
    with pytest.raises(ValueError):
        stress_scenario(w,e,[-.08,-.06],bounds=b,constraints=([[-1,1]],[0]))
    with pytest.raises(ValueError):
        stress_scenario([1],[[10]],[-.2],bounds=[[-.2,0]])
