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


async def model_examples():
    # Use only the configured local service, never cloud or live portfolio data.
    model = os.getenv("OLLAMA_MODEL")
    if not model or not model.lower().startswith("qwen3:8b"):
        return dict(status="blocked", reason="Configured local Qwen3 8B required", evaluated=0)
    import httpx
    try:
        async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
            response = await client.get(providers.model_url()+"/api/tags")
            response.raise_for_status()
            if model not in {m["name"] for m in response.json()["models"]}:
                return dict(status="blocked", reason="Local model not installed", evaluated=0)
    except Exception:
        return dict(status="blocked", reason="Local service unavailable", evaluated=0)
    selected = [(c,t) for index in range(10) for c,titles in CASES.items() for t in titles[index:index+1]][:50]
    output = []
    for i,(category,title) in enumerate(selected):
        published = (datetime.now(timezone.utc)-timedelta(days=1+3*i)).isoformat()
        uid, = lc.archive_articles([dict(title=title, source=f"fixture-{i}", published_at=published)])
        # Each example is distinct; previous cases cannot affect the prompt.
        await ne.process_one(model)
        event = store.get_record(ne.EVENTS, uid)
        result = store.get_record(ne.ANALYSES, event["revision"])
        job = store.get_record(ne.JOBS,event["revision"])
        output.append(dict(category=category,title=title,job=job["status"],analysis=result))
    return dict(status="requires_independent_review", evaluated=len(output),
                complete=sum(bool(r["analysis"] and r["analysis"].get("completeness") == "structured") for r in output),
                persisted=sum(r["analysis"] is not None for r in output), examples=output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", action="store_true")
    args = parser.parse_args()
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).with_name(".env"))
    report = {"deterministic": benchmark(), "matching": matching_benchmark(), "matching_holdout": dict(matching_benchmark("news_matching_holdout.json"), status="tuned_regression_not_independent"),
              "matching_challenge": matching_benchmark("news_matching_challenge.json")}
    if args.model:
        with tempfile.TemporaryDirectory() as work:
            os.environ["CLARITY_DB"] = str(Path(work)/"acceptance.sqlite3")
            os.environ["DATABASE_URL"] = ""
            report["local_model"] = asyncio.run(model_examples())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.model and report["local_model"]["status"]=="blocked":
        raise SystemExit(2)
