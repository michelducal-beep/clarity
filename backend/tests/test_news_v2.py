from datetime import datetime, timedelta, timezone
import asyncio
import pytest
import store, live_context as lc, news_events as ne, newsroom

@pytest.fixture
def clock(tmp_path,monkeypatch):
    at=datetime.now(timezone.utc)-timedelta(seconds=5)
    monkeypatch.setenv("DATABASE_URL","")
    monkeypatch.setenv("CLARITY_DB",str(tmp_path/"v2.sqlite"))
    monkeypatch.setattr(lc,"instant",lambda:at)
    return at

def raw(at,title,source="Wire",url=None):
    return dict(title=title,published_at=at.isoformat(),source=source,url=url)

def test_exact_168h_window_and_old_event_archive(clock):
    floor=clock-timedelta(hours=168)
    ids=lc.archive_articles([raw(floor,"Apple earnings published"),raw(floor-timedelta(microseconds=1),"NVIDIA earnings published"),raw(clock-timedelta(days=6),"Fed cuts interest rates")])
    assert len(ids)==3
    rows=lc.recent_items({}, {})
    assert {r["title"] for r in rows}=={"Apple earnings published","Fed cuts interest rates"}
    assert len(store.records(ne.EVENTS))==3
    assert {r["title"] for r in store.public_records(ne.ARTICLES,start=floor,end=clock)}=={"Apple earnings published","Fed cuts interest rates"}

def test_active_old_event_requires_real_update(clock):
    old=raw(clock-timedelta(days=9),"Apple annual earnings release","Wire","https://example.test/a")
    uid,=lc.archive_articles([old])
    # Re-fetching the same article does not advance publication.
    lc.archive_articles([old])
    assert lc.recent_items({}, {})==[]
    old["published_at"]=(clock-timedelta(hours=1)).isoformat()
    old["title"]="Apple annual earnings release corrected"
    assert lc.archive_articles([old])=={uid}
    result=lc.recent_items({}, {})[0]
    assert result["active_update"] and result["id"]==uid

def test_window_has_no_newest_100_cap(clock):
    rows=[raw(clock-timedelta(hours=10),f"Different company filing identifier {i}",f"Wire{i}") for i in range(110)]
    lc.archive_articles(rows)
    assert len(lc.recent_items({},{}))==110

def test_pagination_resume_and_coverage(clock,monkeypatch):
    monkeypatch.setenv("NEWS_MARKETAUX_MAX_PAGES","1")
    calls=[]
    async def news_page(start,end,page):
        calls.append((start,end,page))
        return {"meta":{"found":2,"returned":1,"limit":1,"page":page},
                "data":[raw(clock-timedelta(days=page),f"Apple guidance version {page}",f"Wire{page}")]}
    monkeypatch.setattr(newsroom.providers,"news_page",news_page)
    first=asyncio.run(newsroom.poll_source("marketaux",clock))
    assert first["status"]=="partial_coverage" and first["cursor"]["page"]==2
    second=asyncio.run(newsroom.poll_source("marketaux",clock+timedelta(minutes=15)))
    assert second["query_complete"] and second["cursor"] is None
    assert calls[0][:2]==calls[1][:2] and calls[1][2]==2
    report=newsroom.coverage(clock+timedelta(minutes=15))
    assert report["window_hours"]==168 and report["sources"]["marketaux"]["archive_count"]==2
    assert report["status"]=="coverage_unconfirmed"

def test_severity_independent_of_weight_and_old_important_rank(clock):
    reg={"NVDA":{"ticker":"NVDA","name":"NVIDIA","kind":"equity","sector":"Information Technology"}}
    titles=[raw(clock-timedelta(days=6),"NVIDIA export controls announced"),raw(clock-timedelta(hours=1),"NVIDIA conference agenda")]
    lc.archive_articles(titles)
    one=lc.recent_items({"NVDA":.1},reg)
    two=lc.recent_items({"NVDA":.9},reg)
    assert one[0]["title"]==two[0]["title"]=="NVIDIA export controls announced"
    assert one[0]["impact_v2"]["portfolio_level"]==two[0]["impact_v2"]["portfolio_level"]=="high"
    assert one[1]["impact_v2"]["portfolio_level"]=="low"
    assert one[0]["impact_v2"]["portfolio_exposure"]==.1 and two[0]["impact_v2"]["portfolio_exposure"]==.9
    assert one[0]["importance"]!=two[0]["importance"] # legacy contract unchanged

def test_sector_library_and_context(clock):
    import economic_intelligence as econ
    rows=econ.seed()
    assert len({r["sector"] for r in rows if r["sector"]!="Asset class"})==11
    assert len(store.records(econ.ARCHIVE))==len(rows)
    assert all(r["validation_status"]=="reference_unvalidated" and r["source"].startswith("https://") for r in rows)
    event=lc._article(raw(clock-timedelta(days=1),"Fed raises interest rates: bank insurance and technology effects"))
    hits=econ.related(event)
    ids={r["id"] for r in hits}
    assert {"tech-capital","bank-rates","life-insurance"}<=ids
    context=ne.public_context(dict(event,article_evidence=[]))
    assert context["sector_mechanisms"] and "portfolio" not in repr(context["sector_mechanisms"]).casefold()
    assert not econ.related(dict(event,published="2000-01-01T00:00:00+00:00"))

def test_six_section_contract_missing_model(clock):
    reg={"NVDA":{"ticker":"NVDA","name":"NVIDIA","kind":"equity","sector":"Information Technology"}}
    uid,=lc.archive_articles([raw(clock-timedelta(days=1),"NVIDIA export controls announced")])
    data=asyncio.run(lc.explain(uid,{"NVDA":1.0},reg))["context"]
    p=data["presentation"]["sections"]
    assert set(p)=={"what_happened","why_it_matters","affected_assets","what_could_happen","what_to_watch","sources_and_details"}
    assert p["why_it_matters"]["note"] is None
    assert p["why_it_matters"]["note_status"]=="awaiting_or_missing_ai"
    assert p["affected_assets"][0]["asset_id"]=="NVDA" and p["affected_assets"][0]["direction"]=="unknown"
    assert not p["what_could_happen"]["forecast"]

@pytest.mark.parametrize("horizon",[1,5,20])
def test_event_simulation_closed_form(horizon):
    import quant_lab
    import numpy as np
    # Analytical independent reference: buy and hold constant growth.
    w=[.4,.6]; data=[[.01,-.005]]*100; shock=[.1,-.05]
    r=quant_lab.event_project(w,data,1000,shock,horizon=horizon,paths=1000)
    base=.4*1.01**horizon+.6*.995**horizon-1
    conditional=.4*1.10*1.01**horizon+.6*.95*.995**horizon-1
    assert r["baseline"]["mean"]==pytest.approx(base)
    assert r["conditional"]["mean"]==pytest.approx(conditional)
    assert r["paired_difference"]["mean"]==pytest.approx(conditional-base)
    assert sum(r["contributions"]["paired_difference"])==pytest.approx(conditional-base)
    assert r["conditional"]["usd_changes"]["p50"]==pytest.approx(1000*conditional)
    assert r["conditional"]["loss_fraction"]==float(conditional < 0)
    assert r["asset_returns"][0]["conditional"]["p50"]==pytest.approx(1.10*1.01**horizon-1)
    assert sum(r["histogram"]["baseline"])==sum(r["histogram"]["conditional"])==1000
    assert len(r["histogram"]["edges"])==len(r["histogram"]["baseline"])+1
    assert r["convergence"]["max_abs"]<1e-12
    zero=quant_lab.event_project(w,data,1000,[0,0],horizon=horizon,paths=1000)
    assert zero["baseline"]==zero["conditional"] and zero["paired_difference"]["mean"]==0

def test_paired_paths_perfect_negative_and_single():
    import quant_lab
    import numpy as np
    data=[[-.03,.03],[.03,-.03]]*70
    negative=quant_lab.event_project([.5,.5],data,1000,[0,0],horizon=1,paths=1000)
    assert negative["baseline"]["percentiles"]=={"p10":0,"p50":0,"p90":0}
    perfect=quant_lab.event_project([.5,.5],[[x[0],x[0]] for x in data],1000,[0,0],horizon=1,paths=1000)
    single=quant_lab.event_project([1],[[x[0]] for x in data],1000,[0],horizon=1,paths=1000)
    assert perfect["baseline"]==single["baseline"]
    assert perfect["baseline"]["percentiles"]["p10"]<0<perfect["baseline"]["percentiles"]["p90"]
    with pytest.raises(ValueError):
        quant_lab.event_project([],[],1000,[],horizon=1)
    with pytest.raises(ValueError):
        quant_lab.event_project([1],[[.01]]*40,1000,[0],horizon=1)

def test_event_scenario_endpoint_cache_and_scope(clock,monkeypatch):
    import live, live_features as lf
    registry={"NVDA":dict(ticker="NVDA",name="NVIDIA",kind="equity",mic="XNAS",currency="USD",providers={"eod":"NVDA.US"})}
    uid,=lc.archive_articles([raw(clock-timedelta(days=1),"NVIDIA earnings report")])
    async def snapshot(_):
        return registry,dict(weights={"NVDA":1.0},total_usd=1000,snapshot_id="controlled",missing=[])
    monkeypatch.setattr(live,"browser_snapshot",snapshot)
    params=dict(event_id=uid,revision=store.get_record(ne.EVENTS,uid)["revision"],visible_positions={"NVDA":1},shocks={"NVDA":.1},assumption_note="Controlled manual hypothetical assumption",paths=1000)
    req=live.BrowserEventScenario(**params)
    assert asyncio.run(live.browser_news_scenario(req))["status"]=="insufficient_evidence"
    today=datetime.now(timezone.utc).date()
    series={str(today-timedelta(days=d)):{"price":100*(1.001**(90-d))} for d in range(90,0,-1)}
    store.archive("live_bars",{f"{lf.VERSION}:EODHD:NVDA.US":dict(source="EODHD",symbol="NVDA.US",retrieved=datetime.now(timezone.utc).isoformat(),bars=series)})
    result=asyncio.run(live.browser_news_scenario(req))
    assert result["status"]=="hypothetical_conditional" and result["sources"]["NVDA"]["data_hash"]
    assert result["scenario_level"]=="B"
    automatic={k:v for k,v in params.items() if k not in ("shocks","assumption_note")}
    auto=asyncio.run(live.browser_news_scenario(live.BrowserEventScenario(**automatic)))
    assert auto["scenario_level"]=="C" and auto["research"]["sample"]==0
    assert "conditional" not in auto
    with pytest.raises(ValueError):
        live.BrowserEventScenario(**dict(automatic,shocks={"NVDA":.1}))
    assert result["calibration"]=="not_event_calibrated" and result["paired_difference"]["mean"]>0
    assert len(result["receipt"])==64
    assert asyncio.run(live.browser_news_scenario(req))["receipt"]==result["receipt"]
    with pytest.raises(Exception) as stale:
        asyncio.run(live.browser_news_scenario(live.BrowserEventScenario(**dict(params,revision="old"))))
    assert stale.value.status_code==409
    with pytest.raises(Exception) as err:
        asyncio.run(live.browser_news_scenario(live.BrowserEventScenario(**dict(params,shocks={"BTC":.1}))))
    assert err.value.status_code==422

def test_syndication_shared_excerpt_guard(clock):
    excerpt="NVIDIA confirms the new annual revenue outlook after reviewing existing customer orders and updated supply contracts with the board and reports the full guidance in its public statement."
    a=raw(clock-timedelta(hours=1),"NVIDIA annual revenue guidance","wire-a")
    b=raw(clock-timedelta(hours=1),"NVDA outlook update","wire-b")
    a["description"]=b["description"]=excerpt
    uid,=lc.archive_articles([a])
    assert lc.archive_articles([b])=={uid}
    c=dict(b,source="wire-c",title="NVDA outlook update $5 million")
    assert lc.archive_articles([c])!={uid}

def test_exhausted_model_response_is_finite(clock,monkeypatch):
    uid,=lc.archive_articles([raw(clock-timedelta(hours=1),"NVIDIA earnings report")])
    event=store.get_record(ne.EVENTS,uid)
    async def invalid(*args):
        raise ne.providers.IntegrationUnavailable("Ollama: niekompletna odpowiedź")
    monkeypatch.setattr(ne.providers,"local_completion",invalid)
    for _ in range(5):
        assert asyncio.run(ne.process_one("qwen3:8b",event["revision"]))
        job=store.get_record(ne.JOBS,event["revision"])
        if job["status"]!="failed":
            store.archive(ne.JOBS,{job["id"]:dict(job,next_at=clock.isoformat())})
    assert job["status"]=="failed" and job["validation_failures"]==5

def test_model_unit_magnitude_rejected(clock):
    import json
    a=raw(clock-timedelta(hours=1),"NVIDIA expects revenue of $5 billion")
    uid,=lc.archive_articles([a])
    event=store.get_record(ne.EVENTS,uid)
    aid=event["article_evidence"][0]["article_id"]
    good=dict(article_id=aid,quote="NVIDIA expects revenue of $5 billion",kind="fact_reported",mechanism="other",direction="uncertain",statement="NVIDIA expects revenue of $5 billion")
    bad=dict(good,kind="hypothesis",statement="Może to oznaczać $5 million.",direction="uncertain")
    result=ne.validate(json.dumps({"claims":[good,bad],"missing_data":[]}),event)
    assert result["discarded"]==1 and len(result["claims"])==1

@pytest.mark.parametrize("problem",["early_empty","duplicate","changed_total","out_of_scope"])
def test_marketaux_does_not_certify_inconsistent_query(clock,monkeypatch,problem):
    monkeypatch.setenv("NEWS_MARKETAUX_MAX_PAGES","1")
    a=raw(clock-timedelta(days=1),"NVIDIA earnings report","WireA")
    async def news_page(start,end,page):
        if page==1:
            return dict(meta=dict(found=2,returned=1,limit=1,page=1),data=[a])
        rows=[] if problem=="early_empty" else [a] if problem=="duplicate" else [
            raw(clock-timedelta(days=8 if problem=="out_of_scope" else 2),"Apple earnings report","WireB")]
        return dict(meta=dict(found=3 if problem=="changed_total" else 2,returned=len(rows),limit=1,page=2),data=rows)
    monkeypatch.setattr(newsroom.providers,"news_page",news_page)
    first=asyncio.run(newsroom.poll_source("marketaux",clock))
    assert first["cursor"]["page"]==2
    second=asyncio.run(newsroom.poll_source("marketaux",clock+timedelta(minutes=15)))
    assert not second["query_complete"] and second["status"]=="pagination_unstable"
    assert second["cursor"]["page"]==1 and second["cursor"]["end"]==first["cursor"]["end"]
    assert len(store.records(ne.ARTICLES))==1

def test_public_acceptance_does_not_pad_or_count_transport_failure(clock,monkeypatch):
    import news_acceptance as acceptance
    import httpx
    uid,=lc.archive_articles([raw(clock-timedelta(hours=1),"NVIDIA earnings report","Fed-test")])
    event=store.get_record(ne.EVENTS,uid)
    monkeypatch.setenv("OLLAMA_MODEL","qwen3:8b")
    class Response:
        def raise_for_status(self): pass
        def json(self): return {"models":[{"name":"qwen3:8b"}]}
    class Client:
        def __init__(self,*args,**kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self,*args): pass
        async def get(self,*args): return Response()
    async def transport_failure(*args,**kwargs):
        ne.providers.ollama_trace.set(({"status":"error","generated_tokens":None},))
        return False
    monkeypatch.setattr(httpx,"AsyncClient",Client)
    monkeypatch.setattr(ne,"process_one",transport_failure)
    result=asyncio.run(acceptance.model_examples(public_events=[event]))
    assert result["dataset_scope"]=="real_public_archived_events"
    assert result["attempted"]==result["available"]==1
    assert result["evaluated"]==result["complete"]==0 and result["status"]=="insufficient_cases"
    assert len(store.records(ne.EVENTS))==1
    async def clipped(*args,**kwargs):
        ne.providers.ollama_trace.set(({"status":"error","stop":"length","generated_tokens":120},))
        return False
    monkeypatch.setattr(ne,"process_one",clipped)
    result=asyncio.run(acceptance.model_examples(public_events=[event]))
    assert result["generated_token_cases"]==1 and result["evaluated"]==0
    assert result["truncated_or_invalid_cases"]==1


def test_marketaux_first_head_and_public_watch_are_archived(clock,monkeypatch):
    calls=[]
    async def broad():
        calls.append("head")
        return {"data":[raw(clock-timedelta(minutes=2),"Fed raises interest rates")]}
    async def watch(symbols):
        calls.append(tuple(symbols))
        return {"data":[raw(clock-timedelta(minutes=1),"NVIDIA export controls announced")]}
    async def page(start,end,page):
        calls.append("page")
        return {"meta":{"found":0,"returned":0,"limit":1,"page":page},"data":[]}
    monkeypatch.setattr(newsroom.providers,"news",broad)
    monkeypatch.setattr(newsroom.providers,"asset_news",watch)
    monkeypatch.setattr(newsroom.providers,"news_page",page)
    monkeypatch.setenv("NEWS_MARKETAUX_MAX_PAGES","2")
    asyncio.run(newsroom.marketaux_cycle(clock))
    assert calls==["head",newsroom.MARKETAUX_PUBLIC_WATCH,"page"]
    state=store.get_record(newsroom.SOURCE_STATE,"marketaux")
    assert state["head"]["status"]==state["watch"]["status"]=="success"
    assert state["watch"]["response_newest"]
    reg={"NVDA":{"ticker":"NVDA","name":"NVIDIA","kind":"equity","sector":"Information Technology"}}
    pending=[]; flow={}
    assessed=lc.personalized_items({"NVDA":1},reg,{"NVDA":1},candidates=pending,diagnostics=flow)
    assert any("NVIDIA" in item["title"] for item in assessed+pending)
    assert flow["fresh_events"]==2
    assert flow["fresh_assessed"]+flow["fresh_pending"]>=1


def test_marketaux_one_page_budget_alternates_watch_and_backfill(clock,monkeypatch):
    calls=[]
    async def broad():
        calls.append("head")
        return {"data":[]}
    async def watch(symbols):
        calls.append("watch")
        return {"data":[]}
    async def page(start,end,page):
        calls.append("page")
        return {"meta":{"found":0,"returned":0,"limit":1,"page":page},"data":[]}
    monkeypatch.setattr(newsroom.providers,"news",broad)
    monkeypatch.setattr(newsroom.providers,"asset_news",watch)
    monkeypatch.setattr(newsroom.providers,"news_page",page)
    monkeypatch.setenv("NEWS_MARKETAUX_MAX_PAGES","1")
    for minute in (0,30,60):
        asyncio.run(newsroom.marketaux_cycle(clock+timedelta(minutes=minute)))
    assert calls==["head","watch","head","page","head","watch"]
