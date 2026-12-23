"""Integration with real database, controlled public feed and model transport."""
import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import pytest

import live_context as lc
import news_events as ne
import store

run = asyncio.run


@pytest.fixture
def db(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "news.sqlite3"))
    return datetime.now(timezone.utc) - timedelta(hours=2)


def article(db, title="NVDA quarterly earnings report beats estimates", source="wire", **kw):
    return dict(title=title, source=source, published_at=db.isoformat(),
                url=f"https://{source}.example/story?utm_source=feed",
                entities=[dict(symbol="NVDA", exchange="NASDAQ")],
                description="The report includes a demand outlook.", **kw)


def test_persistent_cluster_and_revision(db, monkeypatch):
    a = article(db)
    b = article(db, "NVDA quarterly earnings report beats estimates today", "other")
    c = article(db, "NVDA quarterly earnings report misses estimates", "third")
    x = lc.archive_articles([a])
    uid, = x
    old = store.get_record(ne.EVENTS, uid)
    assert lc.archive_articles([a]) == x
    assert len(store.records(ne.JOBS)) == 1
    assert lc.archive_articles([b]) == x
    updated = store.get_record(ne.EVENTS, uid)
    assert updated["revision"] != old["revision"] and updated["article_count"] == 2
    assert updated["independent_sources"] is None
    assert store.get_record(ne.REVISIONS, old["revision"]) == old
    assert store.get_record(ne.JOBS, old["revision"])["status"] == "superseded"
    assert lc.archive_articles([c]) != x
    assert len(store.records(ne.EVENTS)) == 2
    assert len(store.records(ne.ARTICLES)) == 3
    assert all(r["first_seen"] and r["content_hash"] and r["url"].endswith("/story") for r in store.records(ne.ARTICLES))


def test_same_url_correction_new_revision(db):
    a = article(db)
    uid, = lc.archive_articles([a])
    first = store.get_record(ne.EVENTS, uid)
    a["description"] = "Correction: source did not provide a demand outlook."
    assert lc.archive_articles([a]) == {uid}
    second = store.get_record(ne.EVENTS, uid)
    assert first["revision"] != second["revision"] and second["article_count"] == 1
    assert first["acquired"] == second["acquired"]
    assert store.get_record(ne.REVISIONS, first["revision"])["article_evidence"][0]["excerpt"] != second["article_evidence"][0]["excerpt"]


def test_reissued_timestamp_and_cover_do_not_reschedule_event(db):
    original=article(db)
    uid,=lc.archive_articles([original])
    first=store.get_record(ne.EVENTS,uid)
    source_cover="https://wire.example/media/photo.jpg"
    lc.archive_articles([dict(original,published_at=(db+timedelta(hours=1)).isoformat(),image_url=source_cover)])
    second,=lc.recent_items({},{})
    assert second["revision"]==first["revision"] and second["last_published"]==original["published_at"]
    assert second["image_url"]==source_cover and len(store.records(ne.JOBS))==1


def test_worker_lease_retry_validation_and_portfolio_repricing(db, monkeypatch):
    uid, = lc.archive_articles([article(db)])
    event = store.get_record(ne.EVENTS, uid)
    job, _ = ne.claim_job()
    assert ne.claim_job() is None
    assert ne.finish(job, error="TestUnavailable")
    assert ne.claim_job() is None
    row = store.get_record(ne.JOBS, event["revision"])
    store.archive(ne.JOBS, {row["id"]: dict(row, next_at=db.isoformat())})
    calls = []

    async def model(model_id, prompt, payload, schema):
        calls.append(payload)
        proof = payload["articles"][0]
        return json.dumps(dict(claims=[
            dict(article_id=proof["article_id"], quote="demand outlook", kind="hypothesis",
                 mechanism="demand", statement="Jeśli popyt wzrośnie, przychody mogą wzrosnąć.", direction="positive"),
            dict(article_id=proof["article_id"], quote="demand outlook", kind="hypothesis",
                 mechanism="demand", statement="Cena wzrośnie o 500%.", direction="positive"),
        ], missing_data=[]))

    monkeypatch.setattr(ne.providers, "local_completion", model)
    assert run(ne.process_one("qwen3:8b"))
    assert not run(ne.process_one("qwen3:8b"))
    assert len(calls) == 1 and "portfolio" not in str(calls) and "weights" not in str(calls)
    reg = {"NVDA": dict(ticker="NVDA", name="NVIDIA", mic="XNAS", kind="equity")}
    a, = lc.recent_items({"NVDA": 1}, reg)
    b, = lc.recent_items({}, reg)
    assert a["semantic"] == b["semantic"]
    assert a["importance"] == 1 and b["importance"] is None
    assert a["semantic"]["discarded"] == 1 and len(a["semantic"]["claims"]) == 1
    assert a["analysis_status"] == "complete" and a["ai_impact"] is None
    assert not ne.finish(job, error="late worker overwrite")


def test_concurrent_ingestion_and_lease(db):
    a = article(db)
    with ThreadPoolExecutor(max_workers=4) as pool:
        ids = list(pool.map(lambda _: lc.archive_articles([a]), range(8)))
    assert all(x == ids[0] for x in ids)
    assert len(store.records(ne.ARTICLES)) == 1 and len(store.records(ne.JOBS)) == 1
    with ThreadPoolExecutor(max_workers=4) as pool:
        leases = list(pool.map(lambda _: ne.claim_job(), range(8)))
    assert sum(x is not None for x in leases) == 1


def test_old_job_cannot_publish_new_revision(db):
    a = article(db)
    uid, = lc.archive_articles([a])
    job, _ = ne.claim_job()
    a["description"] = "The company withdrew its outlook."
    lc.archive_articles([a])
    assert not ne.finish(job, {"claims": []})
    assert store.get_record(ne.EVENTS, uid)["revision"] != job["id"]
    assert not store.records(ne.ANALYSES)


# 75 independent deterministic portfolio cases, including zero/partial ETF
# weight and direct/indirect capital. Reference uses decimal arithmetic.
@pytest.mark.parametrize("stock,fund", [(i, j) for i in range(5, 80, 5) for j in (0, 5, 10, 15, 20)])
def test_exposure_reference(db, stock, fund):
    raw = article(db)
    row = lc._article(raw)
    w = {"NVDA": stock / 100, "SPY": fund / 100, "AAPL": 1 - (stock + fund) / 100}
    reg = {"NVDA": dict(ticker="NVDA", name="NVIDIA", mic="XNAS", kind="equity"),
           "SPY": dict(ticker="SPY", name="SPDR fund", kind="etf"),
           "AAPL": dict(ticker="AAPL", name="Apple", kind="equity")}
    old = (db-timedelta(days=1)).isoformat()
    composition = dict(fund="SPY", weights={"NVDA": .1, "AAPL": .2},
                       observed_at=old, evidence="controlled holding report")
    # Future composition must never affect historical data.
    future = dict(composition, observed_at=(db+timedelta(days=1)).isoformat(), weights={"NVDA": .9})
    x = lc._exposure(row, w, reg, lc._index(reg), [], [composition, future])
    expected = Decimal(stock) / 100
    look = Decimal(fund) / 100 * Decimal(".1")
    assert x["direct"] == pytest.approx(float(expected), abs=1e-12)
    assert x["lookthrough_exposure"] == pytest.approx(float(look), abs=1e-12)
    assert x["importance"] == pytest.approx(float(expected + look / 2), abs=1e-12)
    assert x["exposure"] == pytest.approx((stock + fund) / 100, abs=1e-12)
    assert x["etf_coverage"]["SPY"] == pytest.approx(.3)


def test_economic_taxonomy_acceptance_corpus():
    from news_acceptance import benchmark
    result = benchmark()
    assert result["cases"] == 150
    assert result["macro_f1"] >= .9


def test_pipeline_archives_official_without_portfolio(db):
    import pipeline
    raw = article(db)
    run(pipeline.feed([0] * len(pipeline.assets), [raw]))
    event, = store.records(ne.EVENTS)
    assert event["quality"] == "official"
    assert event["article_evidence"][0]["content_status"] == "excerpt"
    assert "weights" not in event and "share" not in event
    assert len(store.records(ne.JOBS)) == 1


def test_model_outage_preserves_queue_after_many_attempts(db, monkeypatch):
    uid, = lc.archive_articles([article(db)])
    event = store.get_record(ne.EVENTS, uid)
    async def down(*args):
        raise ne.providers.IntegrationUnavailable("private endpoint unavailable")
    monkeypatch.setattr(ne.providers, "local_completion", down)
    for _ in range(7):
        assert run(ne.process_one("qwen3:8b"))
        job = store.get_record(ne.JOBS, event["revision"])
        assert job["status"] == "waiting_model"
        assert "private endpoint" not in str(job)
        store.archive(ne.JOBS, {job["id"]: dict(job, next_at=db.isoformat())})
    async def restored(model, prompt, payload, schema):
        proof = payload["articles"][0]
        return json.dumps(dict(claims=[dict(article_id=proof["article_id"], quote="demand outlook",
            kind="hypothesis", mechanism="demand", statement="Popyt może zmienić marże.", direction="uncertain"),
            {"article_id":"invalid", "unexpected": True}], missing_data=[]))
    monkeypatch.setattr(ne.providers, "local_completion", restored)
    assert run(ne.process_one("qwen3:8b"))
    output = store.get_record(ne.ANALYSES, event["revision"])
    assert output["status"] == "partial_semantics" and output["discarded"] == 1


def test_reclaim_after_restart(db):
    import os
    import subprocess
    import sys
    uid, = lc.archive_articles([article(db)])
    leased, _ = ne.claim_job()
    store.archive(ne.JOBS, {leased["id"]: dict(leased, next_at=db.isoformat())})
    # A separate Python process reopens the same real SQLite database.
    result = subprocess.run([sys.executable, "-c",
        "import news_events as n,json; print(json.dumps(n.claim_job()[0]))"],
        capture_output=True, text=True, timeout=30, check=True, env=os.environ.copy())
    new = json.loads(result.stdout)
    assert new["id"] == leased["id"] and new["lease"] != leased["lease"]
    assert not ne.finish(leased, error="late")
    assert ne.finish(new,error="retry")


def test_multi_label_and_distinct_actor_order(db):
    a=lc._article(article(db,"AAPL acquisition of NVDA"))
    b=lc._article(article(db,"NVDA acquisition of AAPL",source="other"))
    assert ne.similarity(a,b) == 0
    a=lc._article(article(db,"Fed raises interest rates amid inflation and trade tariffs"))
    assert set(a["categories"]) >= {"rates","inflation","monetary","trade"}
    a=lc._article(article(db,"BTC regulation proposal advances"))
    assert "crypto_regulation" in a["categories"]


def test_matching_control_set():
    from news_acceptance import matching_benchmark
    result = matching_benchmark()
    assert result["dedup"]["cases"] == 32 and result["dedup"]["f1"] >= .95
    assert result["entity"]["cases"] == 30 and result["entity"]["f1"] >= .95


def test_fred_current_vintage_parser(monkeypatch):
    import providers
    async def fetch(*args, **kwargs):
        return b"observation_date,DFF\n2025-01-03,4.3\n2025-01-02,4.4\n2099-01-01,99\n"
    monkeypatch.setattr(providers, "fetch", fetch)
    result = run(providers.fred())
    assert result["date"].isoformat()=="2025-01-03" and result["percent"]==4.3


def test_risk_context_reference_and_missing(db):
    import live_features as lf
    import math
    today = lc.instant().date()
    # 100 common closes, identical series and equal weights -> equal Euler
    # risk contributions by symmetry, independent of covariance estimator.
    dates=[today-timedelta(days=i) for i in range(100,0,-1)]
    values=[100]
    for i in range(1,len(dates)):
        values.append(values[-1]*(1+(.012 if i%2 else -.009)))
    reg={k:dict(ticker=k,kind="equity",currency="USD",providers={"eod":f"{k}.US"}) for k in ("AAA","BBB")}
    for k in reg:
        store.archive("live_bars",{f"{lf.VERSION}:EODHD:{k}.US":dict(source="EODHD",symbol=f"{k}.US",
            retrieved=lc.instant().isoformat(),bars={d.isoformat():dict(price=v) for d,v in zip(dates,values)})})
    result=lc.portfolio_risk_context({"AAA":.5,"BBB":.5},reg,["AAA"])
    assert result["status"]=="success" and result["observations"]==99
    assert result["affected_risk_share"]==pytest.approx(.5,abs=1e-12)
    assert result["affected_contributions"]["AAA"]==pytest.approx(result["volatility"]/2,abs=1e-12)
    assert result["correlation"][0][1]==pytest.approx(1)
    assert lc.portfolio_risk_context({"AAA":.5,"CCC":.5},reg,["AAA"])["status"]=="insufficient_evidence"


def test_public_observations_is_not_bound_to_server_book(db, monkeypatch):
    import observed
    registry={"A":dict(kind="equity",currency="USD",providers={"eod":"A.US"})}
    store.archive(observed.QUEUE,{"k":dict(uid="k",asset="A",symbol="A.US",benchmark="SPY.US",source="EODHD",
        seen=(db-timedelta(days=10)).isoformat())})
    seen=[]
    async def history(source,symbol,today):
        seen.append(symbol)
        return {},False
    monkeypatch.setattr(observed.lf,"history",history)
    assert run(observed.daily({},registry))["series"] == 0
    assert run(observed.daily({},registry,public_scope=True))["series"] == 2
    assert sorted(seen)==["A.US","SPY.US"]


def test_market_model_separates_expected_and_unexpected_returns():
    import impact
    import numpy as np
    # True pre-event model: r_a=0.001+1.5*r_b, explicit shock .02
    b=np.tile(np.array([-.012,.009,.005,-.002]),35)
    a=.001+1.5*b
    a[122:127]+=.02
    x=impact.market_model_reaction(a,b,122,5)
    assert x["status"]=="descriptive_only"
    assert x["alpha"]==pytest.approx(.001,abs=1e-12)
    assert x["beta"]==pytest.approx(1.5,abs=1e-12)
    assert x["car"]==pytest.approx(.1,abs=1e-12)
    assert impact.market_model_reaction(a,b,10,5)["status"]=="insufficient_evidence"
    assert impact.market_model_reaction(a,np.zeros_like(b),122,5)["reason"]=="flat"


def test_ordinary_language_issuer_not_portfolio_link(db):
    import pipeline
    reg={"AAPL":dict(ticker="AAPL",name="Apple",mic="XNAS",kind="equity")}
    for title in ("Apple harvest delayed by bad weather","APPLE orchard suffers drought"):
        raw=lc._article(dict(title=title,source="fixture",published_at=db.isoformat()))
        row=lc._exposure(raw,{"AAPL":1},reg,lc._index(reg),[],[])
        assert row["symbols"]==[] and "AAPL" not in pipeline.mentions(title)


def test_scenario_reference_and_no_private_snapshot(db):
    uid, = lc.archive_articles([article(db)])
    reg={"NVDA":dict(ticker="NVDA",name="NVIDIA",mic="XNAS",kind="equity"),
         "AAPL":dict(ticker="AAPL",name="Apple",mic="XNAS",kind="equity")}
    store.archive("financial_snapshot_v1",{"private":dict(weights={"NVDA":.4,"AAPL":.6},secret="private_scope")})
    ctx=lc._context(uid,{"NVDA":.4,"AAPL":.6},reg)
    assert "private_scope" not in str(ctx)
    assert [r["contribution"] for r in ctx["sensitivity"]]==pytest.approx([-.02,.02],abs=1e-12)
    assert lc._context(uid,{},reg)["sensitivity"]==[]


def test_observed_market_model_is_append_only(db):
    import observed
    import live_features as lf
    today=lc.instant().date()
    days=[today-timedelta(days=i) for i in range(150,0,-1)]
    seen=today-timedelta(days=7)
    values={"A.US":[100],"SPY.US":[100]}
    for i,day in enumerate(days[1:],1):
        benchmark=.01 if i%2 else -.009
        asset=.001+1.5*benchmark+(.02 if day>seen+timedelta(days=1) else 0)
        values["SPY.US"].append(values["SPY.US"][-1]*(1+benchmark))
        values["A.US"].append(values["A.US"][-1]*(1+asset))
    for k,v in values.items():
        store.archive("live_bars",{f"{lf.VERSION}:EODHD:{k}":dict(bars={d.isoformat():dict(price=p) for d,p in zip(days,v)})})
    store.archive(observed.QUEUE,{"k":dict(uid="k",asset="A",symbol="A.US",benchmark="SPY.US",source="EODHD",
        seen=datetime.combine(seen,datetime.min.time(),timezone.utc).isoformat(),published=db.isoformat(),event="e",category="rates",event_revision="r")})
    assert observed.settle()==2
    outcome=store.get_record(observed.DONE,"k:5")
    assert outcome["market_model"]["car"]==pytest.approx(.1,abs=1e-9)
    assert outcome["validation_status"]=="observed_unverified" and outcome["event_revision"]=="r"
    assert observed.settle()==0 and store.get_record(observed.DONE,"k:5")==outcome
    assert len(observed.event_outcomes("e"))==2


def test_public_context_no_later_macro_or_portfolio(db):
    import regimes
    before=(db-timedelta(days=1)).isoformat()
    after=(db+timedelta(days=1)).isoformat()
    # use a current observation date so panel marks it fresh
    for code,available in (("DFF",before),("DGS10",after)):
        store.archive("macro_v1",{code:dict(values={str(db.date()):4.5},available_at=available,
                      source="FRED",unit="percent",input_id=code)})
    store.archive("financial_snapshot_v1",{"secret":{"weights":{"NVDA":1},"marker":"private_scope"}})
    uid,=lc.archive_articles([article(db)])
    context=ne.public_context(store.get_record(ne.EVENTS,uid))
    assert "DFF" in context["macro"] and "DGS10" not in context["macro"]
    assert "private_scope" not in str(context) and "weights" not in str(context)


def test_claim_horizon_countercase_validation(db):
    uid,=lc.archive_articles([article(db)])
    event=store.get_record(ne.EVENTS,uid)
    r=event["article_evidence"][0]
    quote="demand outlook"
    fact=dict(article_id=r["article_id"],quote=quote,kind="fact_reported",
              mechanism="demand",statement=quote,direction="positive")
    hypothesis=dict(article_id=r["article_id"],quote=quote,kind="hypothesis",
                    mechanism="demand",statement="Popyt może wpłynąć na przychody.",direction="mixed",
                    subject="przychody",horizon="months",countercase="Jeśli koszty wzrosną, marże mogą spaść.")
    out=ne.validate(json.dumps({"claims":[fact,hypothesis]}),event)
    assert out["completeness"]=="structured" and out["claims"][0]["direction"]=="uncertain"
    assert out["claims"][1]["horizon"]=="months"
    out=ne.validate(json.dumps({"claims":[fact,dict(hypothesis,countercase="Marże spadną o 88%.")]}),event)
    assert out["status"]=="partial_semantics" and out["discarded"]==1


def test_opt_in_official_fred_json_adapter(monkeypatch,db):
    import providers
    import regimes
    day=str(lc.instant().date())
    observed=str((lc.instant()-timedelta(days=1)).date())
    calls=[]
    async def fetch(url,params,**kwargs):
        calls.append((url,params))
        return {"observations":[dict(date=observed,value="4.25",realtime_start=day,realtime_end=day)]}
    monkeypatch.setattr(providers,"fetch",fetch)
    monkeypatch.setenv("FRED_API_KEY","a"*32)
    result=run(providers.fred())
    assert result["percent"]==4.25 and result["transport"]=="official_json_api"
    assert calls[0][0]=="https://api.stlouisfed.org/fred/series/observations"
    assert calls[0][1]["series_id"]=="DFF" and calls[0][1]["realtime_end"]==day
    assert "a"*32 not in str(result)
    run(regimes.update("DFF"))
    assert store.get_record("macro_v1","DFF")["transport"]=="official_json_api"
    assert "a"*32 not in str(store.get_record("macro_v1","DFF"))
    monkeypatch.setenv("FRED_API_KEY","invalid")
    with pytest.raises(providers.IntegrationUnavailable):
        run(providers.fred())


def test_matching_receipt_and_distinct_magnitude(db):
    a=article(db,"NVDA quarterly revenue guidance of $5 billion","one")
    b=article(db,"NVDA quarterly revenue guidance of $5 million","two")
    first,=lc.archive_articles([a])
    second,=lc.archive_articles([b])
    assert first!=second
    c=article(db,"NVIDIA quarterly revenue guidance of $5 billion","three")
    assert lc.archive_articles([c])=={first}
    rows=store.get_record(ne.EVENTS,first)["article_evidence"]
    match=next(r["matching"] for r in rows if r["source"]=="three")
    assert match["mode"]=="lexical_match" and match["matched_event"]==first
    assert match["candidates"][0]["score"]==1.0 and match["version"]==ne.MATCH_VERSION


def test_ambiguous_near_tie_remains_separate(db,monkeypatch):
    x,=lc.archive_articles([article(db,"NVDA quarterly earnings increase","one")])
    y,=lc.archive_articles([article(db,"NVDA quarterly earnings fall","two")])
    assert x!=y
    # Controlled ambiguity isolates clustering policy from lexical scoring.
    monkeypatch.setattr(ne,"similarity",lambda a,b:.84 if a["id"]==x else .80)
    z,=lc.archive_articles([article(db,"NVDA quarterly earnings announced","three")])
    assert z not in (x,y)
    event=store.get_record(ne.EVENTS,z)
    evidence=event["article_evidence"][0]["matching"]
    assert evidence["mode"]=="ambiguous_new_cluster" and len(evidence["candidates"])==2


def test_controlled_portfolio_relevance_recall():
    from news_acceptance import relevance_benchmark
    result=relevance_benchmark()
    assert result["cases"]==20
    assert result["recall"]>=.95 and result["fp"]==0
