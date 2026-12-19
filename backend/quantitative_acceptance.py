"""Portable V4 evidence, run through existing news_v2_acceptance.py entrypoint.

Controlled inputs only; no private data, paid providers, cloud models or trades.
"""
import math
import os
import statistics
import time
import numpy as np
from quant_validation import risk_backtest, optimization_backtest, simulation_backtest
from quant import historical_tail
import portfolio_chat
import providers


def controlled():
    r=np.random.default_rng(591).normal(0,[.025,.008,.015],(365,3))
    r+=np.random.default_rng(42).normal(0,.004,(365,1))
    w=[.2,.3,.5]
    results={}
    for name,fn,kwargs in [
        ("risk",risk_backtest,{}),("optimization_gross",optimization_backtest,{}),
        ("optimization_cost_20bps",optimization_backtest,{"cost_bps":20}),
        ("simulation",simulation_backtest,{})
    ]:
        started=time.perf_counter()
        result=fn(w,r,**kwargs)
        results[name]=dict({k:v for k,v in result.items() if k not in ("records","windows")},
                           elapsed_ms=round((time.perf_counter()-started)*1000,2),
                           test_records=len(result.get("records",[])),test_windows=len(result.get("windows",[])))
    return dict(scope="fixed seeded synthetic aligned returns; never empirical market calibration",results=results)


async def model_examples():
    model=os.getenv("OLLAMA_MODEL")
    if not model or not model.lower().startswith("qwen3:8b"):
        return dict(status="blocked",reason="Configured local Qwen3 8B required",evaluated=0,target_cases=50)
    import httpx
    try:
        async with httpx.AsyncClient(timeout=5,trust_env=False) as client:
            response=await client.get(providers.model_url()+"/api/tags")
            response.raise_for_status()
            if model not in {m["name"] for m in response.json()["models"]}:
                return dict(status="blocked",reason="Local model not installed",evaluated=0,target_cases=50)
    except (ValueError,httpx.HTTPError,KeyError,TypeError,providers.IntegrationUnavailable):
        return dict(status="blocked",reason="Local service unavailable",evaluated=0,target_cases=50)
    ids=["PUBLIC-FIXTURE-A","PUBLIC-FIXTURE-B","PUBLIC-FIXTURE-C"]
    topics=[
        ("Ryzyko portfela, VaR i ES. Wyjaśnij jednostki.","portfolio_risk"),
        ("Walidacja ryzyka portfela VaR i kowariancji.","risk_model_validation"),
        ("Backtest optymalizacji portfela. Porównaj benchmarki i koszty.","allocation_validation"),
        ("Kalibracja Monte Carlo portfela. Oceń pokrycie i CRPS.","monte_carlo_validation"),
        ("Oceń koncentrację i dywersyfikację portfela.","portfolio_risk"),
    ]
    rows=[]
    for i in range(10):
        w=[.2+i*.02,.3,.5-i*.02]
        r=np.random.default_rng(100+i).normal(0,[.025,.008,.015],(300+i*3,3))
        mapping=dict(zip(ids,w))
        for j,(question,expected) in enumerate(topics):
            async def runner(tool,assets):
                if tool=="portfolio_risk":
                    tail=historical_tail(r@w)
                    from quant import analyze
                    a=analyze(w,r)
                    return dict(status="success",as_of="2026-01-02",observations=len(r),metrics=dict(
                        volatility=a["volatility"],var_95=tail["var"],es=tail["es"],loss_method=tail,
                        capital_hhi=float(np.dot(w,w)),effective_holdings=a["effective_positions"]))
                fn={"risk_model_validation":risk_backtest,"allocation_validation":optimization_backtest,
                    "monte_carlo_validation":simulation_backtest}.get(tool)
                if fn is None:
                    return dict(status="insufficient_evidence",reason="no other controlled inputs")
                result=fn(w,r)
                return {k:v for k,v in result.items() if k not in ("records","windows")}
            facts={"wagi":mapping,"data_scope":"controlled synthetic returns, not real portfolio"}
            started=time.perf_counter()
            result=await portfolio_chat.answer(portfolio_chat.Question(question=question,revision="v4-controlled"),facts,runner,ids)
            trace=result.get("diagnostics",{})
            transport=trace.get("inference",[])
            actual=any(t.get("status")=="complete" and (t.get("generated_tokens") or 0)>0 for t in transport)
            clipped=any(t.get("status")=="partial" or t.get("stop") in ("length","invalid_json") for t in transport)
            rows.append(dict(case=f"{i}-{j}",question=question,scope="controlled",status=result.get("status"),
                             response=result.get("answer"),elapsed_ms=round((time.perf_counter()-started)*1000),
                             actual_generation=actual,transport_clipped=clipped,tools=trace.get("tools"),
                             expected_tool=expected,expected_tool_called=any(t.get("tool")==expected for t in trace.get("tools",[])),
                             inference=transport,reference=facts,expert_review=dict(score=None,critical_error=None,
                                 fallback_justified=None,status="awaiting_independent_review")))
    completed=[x for x in rows if x["actual_generation"]]
    timing=sorted(x["elapsed_ms"] for x in completed)
    return dict(status="requires_independent_review" if len(completed)==50 else "insufficient_cases",
                target_cases=50,attempted=len(rows),evaluated=len(completed),
                tool_calls_correct=sum(x["expected_tool_called"] for x in completed),
                transport_clipped=sum(x["transport_clipped"] for x in completed),
                median_ms=statistics.median(timing) if timing else None,
                p95_ms=timing[math.ceil(.95*len(timing))-1] if timing else None,
                expert_score=None,critical_errors=None,unjustified_fallbacks=None,
                rubric={"facts_units_calculations":30,"economic_reasoning":25,"tools":20,"completeness":15,"traceability_uncertainty":10},
                dataset_scope="50 controlled portfolio questions, actual local model transport only",cases=rows)
