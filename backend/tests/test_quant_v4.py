"""V4 reference/edge regressions — controlled inputs, not market observations."""
from datetime import UTC, date, datetime, timedelta
from fractions import Fraction
import asyncio
import math
import numpy as np
import pytest
import quant
import live_features as lf
import live
import live_book
import live_nav
import comparisons


def days(n, end=None):
    end = end or datetime.now(UTC).date()
    return [str(end-timedelta(days=n-i)) for i in range(n)]


def test_exact_tail_mass_cross_engine_reference():
    p = np.r_[-.2,-.08,-.04,-.02,np.repeat(.001,57)]
    # 61 * 5% = 3.05 observations. Include only .05 of fourth loss.
    expected = float((Fraction(20,100)+Fraction(8,100)+Fraction(4,100)+Fraction(1,20)*Fraction(2,100))/Fraction(61,20))
    risk = quant.diagnostics([1],p[:,None])
    live_risk = lf.summarize(p[:,None],["A"],{"A":{"kind":"equity"}},{"A":1},days(len(p)),252)["metrics"]
    assert risk["es"] == pytest.approx(expected,abs=1e-14)
    assert live_risk["es"] == pytest.approx(expected,abs=1e-14)
    assert risk["var"] == live_risk["var_95"] == pytest.approx(.02)
    assert live_risk["tail_mass"] == pytest.approx(3.05)
    assert live_risk["loss_method"]["method"] == "historical_exact_tail_mass_v2"
    assert quant.historical_tail(np.full(100,.01))["es"] == pytest.approx(-.01)
    assert quant.historical_tail(np.r_[np.repeat(-.1,5),np.zeros(95)])["tail_count"]==5


@pytest.mark.parametrize("bad",[-1.2,-1,float("nan"),float("inf")])
def test_bad_simple_return_refused_by_direct_engine(bad):
    p=np.zeros((60,1)); p[0,0]=bad
    with pytest.raises(ValueError):
        quant.analyze([1],p)
    with pytest.raises(ValueError):
        quant.diagnostics([1],p)
    with pytest.raises(ValueError):
        lf.summarize(p,["A"],{"A":{"kind":"equity"}},{"A":1},days(len(p)),252)


def test_history_identity_future_and_non_completed_rejected():
    now=datetime.now(UTC)
    row={"source":"EODHD","symbol":"A.US","retrieved":now.isoformat(),
         "bars":{str(now.date()-timedelta(days=1)):{"price":100}}}
    assert list(lf.history_series(row,"EODHD","A.US",now.date()).values())==[100]
    for broken in (dict(row,symbol="B.US"),
                   dict(row,retrieved=(now+timedelta(days=1)).isoformat()),
                   dict(row,bars={str(now.date()):{"price":1}}),
                   dict(row,bars={str(now.date()-timedelta(days=1)):{"price":True}})):
        with pytest.raises(ValueError):
            lf.history_series(broken,"EODHD","A.US",now.date())


def test_benchmark_identity_and_relative_wealth_independent_of_column_order():
    end=datetime.now(UTC).date(); dates=days(81,end)
    b=np.tile([.01,-.005],40); a=2*b
    benchmark=dict(zip(dates,100*np.cumprod(np.r_[1,1+b])))
    asset=dict(zip(dates,100*np.cumprod(np.r_[1,1+a])))
    sources={"__benchmark__":"EODHD/SPY.US","A":"EODHD/A.US"}
    first=comparisons.calculate({"A":1},"SPY",{"__benchmark__":benchmark,"A":asset},end,False,sources)
    second=comparisons.calculate({"A":1},"SPY",{"A":asset,"__benchmark__":benchmark},end,False,sources)
    assert first.beta == second.beta == pytest.approx(2)
    assert first.tracking_error_annualized==pytest.approx(np.std(b,ddof=1)*252**.5)
    assert first.relative_wealth_fraction==pytest.approx(math.prod(1+a)/math.prod(1+b)-1)
    assert first.excess_fraction==pytest.approx(math.prod(1+a)-math.prod(1+b))
    with pytest.raises(ValueError):
        comparisons.calculate({"A":1},"SPY",{"A":asset},end,False,sources)


def test_live_optimization_does_not_fetch_second_panel(monkeypatch):
    end=datetime.now(UTC).date(); dates=days(150,end)
    calls=[]
    reg={k:{"kind":"equity","currency":"USD","providers":{"eod":k+".US"}} for k in ("A","B")}
    async def history(source,symbol,today):
        calls.append(symbol)
        if calls.count(symbol)>1:
            pytest.fail("Optimization reread market data after fitting")
        scale=.015 if symbol=="A.US" else .003
        values=100*np.cumprod(1+scale*np.sin(np.arange(len(dates))/3))
        return {"source":source,"symbol":symbol,"retrieved":datetime.now(UTC).isoformat(),
                "bars":{d:{"price":float(v)} for d,v in zip(dates,values)}},False
    monkeypatch.setattr(lf,"history",history)
    result=asyncio.run(live.optimize_weights({"A":.5,"B":.5},reg))
    assert result["status"]=="success"
    assert calls==["A.US","B.US"]
    assert len(result["panel_receipt"])==64
    assert result["after"]["metrics"]["volatility"]<=result["metrics"]["volatility"]


def test_future_cash_is_not_invested(monkeypatch):
    end=datetime.now(UTC).date(); dates=days(80,end)
    panel={"status":"success","assets":["A"],"returns":[[.01]]*80,"dates":dates,
           "sources":{"A":{"source":"controlled"}},"panel_receipt":"a"*64}
    async def history(*args): return panel
    monkeypatch.setattr(live,"historical_panel",history)
    result=asyncio.run(live.project_weights({"A":1},1000,{},cash_usd=500,cash_known=True))
    assert result["status"]=="success" and result["invested_usd"]==500 and result["cash_usd"]==500
    assert result["cash_policy"]=="fixed_idle_usd_no_interest"
    assert result["history"][-1]["real"][0]==pytest.approx([500+500*1.01**63]*3)
    assert result["history"][-1]["real"][1]==pytest.approx([500+500*1.01**63]*3)


def test_cash_and_invested_weights_separate():
    when=datetime.now(UTC)-timedelta(days=3)
    def row(kind,uid,qty,price=None,asset="CASH"):
        return dict(kind=kind,uid=uid,asset_id=asset,at=when.isoformat(),quantity=str(qty),
                    currency="USD",**({"price":str(price)} if price is not None else {}))
    deposit=row("deposit","deposit-v4",1000)
    buy=row("buy","buy-v4",4,100,"A")
    valuation=live_book.value([deposit,buy],{"A":{"status":"success","price_usd":125}})
    assert valuation["total_usd"]==1100 and valuation["invested_usd"]==500
    assert valuation["cash_usd"]==600 and valuation["weights"]=={"A":1}
    assert valuation["account_weights"]==pytest.approx({"A":5/11,"CASH":6/11})
    missing=live_book.value([deposit,buy],{})
    assert missing["total_usd"] is None and missing["invested_usd"] is None and missing["account_weights"]=={}
    assert live_book.value([deposit],{})["account_weights"]=={"CASH":1}


def test_invalid_nav_day_is_not_a_fake_mark():
    first=datetime.now(UTC).date()-timedelta(days=4)
    today=first+timedelta(days=3)
    buy=dict(kind="buy",uid="buy-nav-v4",asset_id="A",at=first.isoformat()+"T01:00:00+00:00",
             quantity="1",price="100",currency="USD")
    series={"A":{str(first):-1, str(first+timedelta(days=1)):float("nan"),str(first+timedelta(days=2)):105}}
    result=live_nav.reconstruct([buy],series,today)
    assert result["missing"]==2
    assert len(result["points"])==1 and result["points"][0]["value"]==105


def test_browser_registry_preserves_verified_listing():
    row={"id":"NVDA","ticker":"NVDA","kind":"equity","activity":"suspended","sector":"Technology"}
    assert live.browser_registry({"NVDA":row})["NVDA"]==row
    assert live.browser_registry({})["NVDA"]["providers"]["eod"]=="NVDA.US"
