"""Offline labeled corpus and opt-in owner-only local Qwen acceptance.

The cases are composed hypotheses, not historical news. Results assess rules,
not economic truth. Run without --model for deterministic evaluation.
"""
import argparse
import asyncio
from collections import Counter
import json
from pathlib import Path
import tempfile
import time
import os
from datetime import datetime, timedelta, timezone

import impact
import news_events as ne
import live_context as lc
import providers
import store

CASES = json.loads(Path(__file__).with_name("news_acceptance_cases.json").read_text())


def f1(tp, fp, fn):
    return 2 * tp / max(1, 2 * tp + fp + fn)


def benchmark():
    labels = [(cat, title) for cat, titles in CASES.items() for title in titles]
    assert len(labels) >= 150 and len({title for _, title in labels}) == len(labels)
    confusion = Counter((c, impact.classify(t)) for c, t in labels)
    scores = {}
    for c in CASES:
        scores[c] = f1(confusion[c, c], sum(v for (a, b), v in confusion.items() if b == c != a),
                       sum(v for (a, b), v in confusion.items() if a == c != b))
    return dict(cases=len(labels), accuracy=sum(confusion[c, c] for c in CASES)/len(labels),
                macro_f1=sum(scores.values())/len(scores), per_category=scores,
                failures=[dict(expected=c, predicted=impact.classify(t), title=t) for c,t in labels if c!=impact.classify(t)])


def matching_benchmark(filename="news_entity_pairs.json"):
    fixtures = json.loads(Path(__file__).with_name(filename).read_text())
    published = (datetime.now(timezone.utc)-timedelta(days=1)).isoformat()
    def row(title):
        return lc._article(dict(title=title, source="controlled", published_at=published))
    pairs = [(yes, a, b, ne.similarity(row(a), row(b)) >= .72) for yes,a,b in fixtures["pairs"]]
    tp = sum(yes and predicted for yes,_,_,predicted in pairs)
    fp = sum(not yes and predicted for yes,_,_,predicted in pairs)
    fn = sum(yes and not predicted for yes,_,_,predicted in pairs)
    registry = {k:dict(ticker=k,name=v["name"],mic=v["exchange"],kind="etf" if k in ("SPY","GLD","VWCE") else "equity") for k,v in providers.assets.items()}
    w = {k:1/len(registry) for k in registry}
    outcomes = []
    for title, expected in fixtures["entities"]:
        result = lc._exposure(row(title), w, registry, lc._index(registry), [], [])
        predicted = {k for k,v in result["evidence"].items() if v["kind"]=="direct"}
        outcomes.append((title,set(expected),predicted))
    ep = sum(len(e & p) for _,e,p in outcomes)
    efp = sum(len(p-e) for _,e,p in outcomes)
    efn = sum(len(e-p) for _,e,p in outcomes)
    return dict(dedup=dict(cases=len(pairs), tp=tp, fp=fp, fn=fn, f1=f1(tp,fp,fn),
                          failures=[dict(expected=yes,a=a,b=b,predicted=predicted) for yes,a,b,predicted in pairs if yes!=predicted]),
                entity=dict(cases=len(outcomes), tp=ep, fp=efp, fn=efn, f1=f1(ep,efp,efn),
                            failures=[dict(title=t,expected=sorted(e),predicted=sorted(p)) for t,e,p in outcomes if e!=p]))


def relevance_benchmark():
    """Controlled known-link recall, not economic relevance on a real portfolio."""
    at=datetime.now(timezone.utc)-timedelta(days=2)
    stamp=(at-timedelta(days=1)).isoformat()
    registry={
        "AAPL":dict(ticker="AAPL",name="Apple",mic="XNAS",kind="equity"),
        "NVDA":dict(ticker="NVDA",name="NVIDIA",mic="XNAS",kind="equity"),
        "SPY":dict(ticker="SPY",name="SPDR fund",mic="ARCX",kind="etf"),
        "BTC":dict(ticker="BTC",name="Bitcoin",kind="crypto"),
    }
    # Fabricated proof labels are confined to this unpersisted fixture.
    edge=dict(source="interest rates",target="AAPL",relationship="controlled_factor",
              verified=True,evidence="synthetic factor link",observed_at=stamp,weight=.5)
    future=dict(edge,source="future supplier",observed_at=(at+timedelta(days=1)).isoformat())
    unverified=dict(edge,source="unverified vendor",verified=False)
    compositions=[dict(fund="SPY",weights={"NVDA":.1},observed_at=stamp,evidence="synthetic ETF composition")]
    weights={"AAPL":.6,"SPY":.4}
    cases=[
        (True,"Apple announces quarterly earnings"),
        (True,"AAPL issues margin guidance"),
        (True,"Apple Inc revises cash flows"),
        (True,"NVIDIA reports quarterly revenue"),
        (True,"NVDA chip sales weaken"),
        (True,"SPY ETF publishes distribution"),
        (True,"SPDR fund updates disclosure"),
        (True,"Interest rates increase after meeting"),
        (True,"Interest rates decline after inflation report"),
        (True,"NVDA and Apple report divergent results"),
        (True,"SPY and Bitcoin move lower"),
        (True,"NVIDIA and BTC report mixed sentiment"),
        (False,"Bitcoin exchange announces new product"),
        (False,"BTC market volatility rises"),
        (False,"Apple harvest delayed by rain"),
        (False,"Copper inventories increase"),
        (False,"Gold futures rally"),
        (False,"Future supplier announces contract"),
        (False,"Unverified vendor issues new guidance"),
        (False,"European Union publishes tax plan"),
    ]
    predictions=[]
    for expected,title in cases:
        row=lc._article(dict(title=title,source="controlled",published_at=at.isoformat()))
        result=lc._exposure(row,weights,registry,lc._index(registry),[edge,future,unverified],compositions)
        predictions.append((expected,title,bool(result["exposure"])))
    tp=sum(e and p for e,_,p in predictions)
    fp=sum(not e and p for e,_,p in predictions)
    fn=sum(e and not p for e,_,p in predictions)
    return dict(cases=len(cases),tp=tp,fp=fp,fn=fn,recall=tp/max(1,tp+fn),
                failures=[dict(title=t,expected=e,predicted=p) for e,t,p in predictions if e!=p],
                scope="synthetic explicit known links only; not independent economic relevance")


async def model_examples(*, public_events=None):
    # Use only the configured local service, never cloud or live portfolio data.
    dataset_scope="real_public_archived_events" if public_events is not None else "controlled_authored_titles"
    model = os.getenv("OLLAMA_MODEL")
    if not model or not model.lower().startswith("qwen3:8b"):
        return dict(status="blocked", reason="Configured local Qwen3 8B required", evaluated=0,dataset_scope=dataset_scope,available=len(public_events) if public_events is not None else 50)
    import httpx
    try:
        async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
            response = await client.get(providers.model_url()+"/api/tags")
            response.raise_for_status()
            if model not in {m["name"] for m in response.json()["models"]}:
                return dict(status="blocked", reason="Local model not installed", evaluated=0,dataset_scope=dataset_scope)
    except Exception:
        return dict(status="blocked", reason="Local service unavailable", evaluated=0,dataset_scope=dataset_scope)
    if public_events is None:
        selected = [(c,t,None) for index in range(10) for c,titles in CASES.items() for t in titles[index:index+1]][:50]
    else:
        selected=[(e["category"],e["title"],e) for e in sorted(public_events,key=lambda r:(r["published"],r["id"]))[:60]]
    output = []
    def completed_transport(row):
        return any(t.get("status")=="complete" and (t.get("generated_tokens") or 0)>0 for t in row["transport"])
    for i,(category,title,event) in enumerate(selected):
        if event is None:
            published = (datetime.now(timezone.utc)-timedelta(days=1+3*i)).isoformat()
            uid, = lc.archive_articles([dict(title=title, source=f"fixture-{i}", published_at=published)])
            event = store.get_record(ne.EVENTS, uid)
        else:
            uid=event["id"]
        providers.ollama_trace.set(())
        started=time.perf_counter()
        await ne.process_one(model,event["revision"])
        elapsed_ms=round((time.perf_counter()-started)*1000)
        event = store.get_record(ne.EVENTS, uid)
        result = store.get_record(ne.ANALYSES, event["revision"])
        job = store.get_record(ne.JOBS,event["revision"])
        output.append(dict(category=category,title=title,event_id=uid,revision=event["revision"],sources=[{k:a.get(k) for k in ("article_id","url","source","published","content_status")} for a in event["article_evidence"]],job=job["status"],analysis=result,elapsed_ms=elapsed_ms,transport=list(providers.ollama_trace.get()),diagnostics=job.get("diagnostics")))
        if sum(completed_transport(r) for r in output)>=50:
            break
    import statistics
    latencies=sorted(r["elapsed_ms"] for r in output if completed_transport(r))
    generated=len(latencies)
    rubric={"facts":25,"economic_mechanism":25,"tools_and_data":15,"personalization":15,"clear_language":10,"sources_and_uncertainty":10}
    for r in output:
        r["expert_review"]={"scores":{k:None for k in rubric},"critical_error":None,"total":None,"status":"awaiting_independent_review"}
    performance={"generated_cases":generated,"median_ms":statistics.median(latencies) if latencies else None,
                 "p95_ms":latencies[max(0,__import__("math").ceil(.95*len(latencies))-1)] if latencies else None}

    complete=sum(bool(completed_transport(r) and r["analysis"] and r["analysis"].get("completeness")=="structured") for r in output)
    completeness=complete/len(output) if output else None
    return dict(status="requires_independent_review" if generated>=50 and completeness>=.95 else "insufficient_cases",
                dataset_scope=dataset_scope,target_cases=50,available=len(public_events) if public_events is not None else 50,
                attempted=len(output),evaluated=generated,complete=complete,completeness_rate=completeness,
                generated_token_cases=sum(any((t.get("generated_tokens") or 0)>0 for t in r["transport"]) for r in output),
                expert_rubric=rubric,expert_score=None,performance=performance,
                persisted=sum(r["analysis"] is not None for r in output),
                actual_transport_cases=sum(bool(r["transport"]) for r in output),
                truncated_or_invalid_cases=sum(any(t.get("stop") in ("length","invalid_json") or t.get("done_reason")=="length" for t in r["transport"]) for r in output),
                fallback_cases=sum(not r["analysis"] for r in output),
                examples=output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", action="store_true")
    args = parser.parse_args()
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).with_name(".env"))
    report = {"deterministic": benchmark(), "matching": matching_benchmark(), "matching_holdout": dict(matching_benchmark("news_matching_holdout.json"), status="tuned_regression_not_independent"),
              "matching_challenge": dict(matching_benchmark("news_matching_challenge.json"), status="tuned_regression_not_independent"),
              "matching_final_challenge": matching_benchmark("news_matching_final_challenge.json"),
              "portfolio_relevance": relevance_benchmark()}
    if args.model:
        with tempfile.TemporaryDirectory() as work:
            os.environ["CLARITY_DB"] = str(Path(work)/"acceptance.sqlite3")
            os.environ["DATABASE_URL"] = ""
            report["local_model"] = asyncio.run(model_examples())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.model and report["local_model"]["status"]=="blocked":
        raise SystemExit(2)
