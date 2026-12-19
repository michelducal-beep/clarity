from datetime import datetime, timedelta, timezone
import asyncio,json
import pytest
import news_events as ne, live_context as lc, store, news_archive, providers

@pytest.fixture
def clock(tmp_path,monkeypatch):
    stamp=datetime.now(timezone.utc)-timedelta(seconds=5)
    monkeypatch.setenv("DATABASE_URL","")
    monkeypatch.setenv("CLARITY_DB",str(tmp_path/"v3.sqlite"))
    return stamp

def test_frozen_corpus_and_details_integrity():
    r=news_archive.frozen()
    assert len(r["records"])==300 and len({v["url"] for v in r["records"]})==300
    assert {v["split"] for v in r["records"]}=={"development","regression","calibration","holdout"}
    assert len([v for v in r["records"] if v["split"]=="holdout"])==60
    assert all(v["publication_precision"]=="date" and "published_at" not in v for v in r["records"])
    d=news_archive.frozen_details()
    assert d["accepted"]==29 and all(v["publication_precision"]=="minute_declared_release" for v in d["records"])

def test_detail_never_fabricates_timestamp():
    row={"publication_date":"2025-02-19","url":"https://www.federalreserve.gov/newsevents/pressreleases/monetary20250219a.htm","id":"id"}
    template='<meta property="og:url" content="'+row["url"]+'"><meta property="og:title" content="Fed release"><p class="article__time">February 19, 2025</p><p class="releaseTime">{}</p>'
    assert news_archive.parse_detail(template.format("For immediate release").encode(),row) is None
    d=news_archive.parse_detail(template.format("For release at 2:00 p.m. EST").encode(),row)
    assert d["published_at"]=="2025-02-19T19:00:00+00:00"

def test_same_publisher_distinct_official_documents(clock):
    rows=[dict(title="Federal Reserve issues statement on banking supervision",published_at=clock.isoformat(),
               source="Fed",url=f"https://www.federalreserve.gov/a{i}.htm") for i in range(2)]
    assert len(lc.archive_articles(rows,True))==2
    assert len(lc.archive_articles([rows[0]],True))==1 and len(store.records(ne.EVENTS))==2

def test_claim_dependency_pruning(clock):
    uid,=lc.archive_articles([dict(title="NVIDIA revenue guidance",published_at=clock.isoformat(),source="Wire")])
    event=store.get_record(ne.EVENTS,uid);aid=event["article_evidence"][0]["article_id"]
    fact=dict(claim_id="a",article_id=aid,quote="NVIDIA revenue guidance",kind="fact_reported",mechanism="other",statement="NVIDIA revenue guidance",direction="uncertain")
    good=dict(fact,claim_id="b",kind="hypothesis",statement="Jeśli popyt spadnie, mogą zmaleć przychody.",depends_on=["a"])
    bad=dict(good,claim_id="bad",subject="AAPL",depends_on=["a"])
    dependent=dict(good,claim_id="dep",depends_on=["bad"])
    cycle=dict(good,claim_id="cycle",depends_on=["cycle"])
    value=ne.validate(json.dumps(dict(claims=[fact,good,bad,dependent,cycle],missing_data=[])),event)
    assert [r["claim_id"] for r in value["claims"]]==["a","b"]
    assert value["validation"]["reasons"]=={"unsupported_subject":1,"dependent_or_cyclic":2}

def test_context_packing_retains_source_and_relevant_mechanism():
    payload={"event":"official report","articles":[{"title":"real evidence","article_id":"x"}],
             "context":{"related":[{"excerpt":"x"*15000},{"excerpt":"y"*15000}],"sector_mechanisms":[{"id":"important","description":"economic mechanism"}]}}
    text,estimate,omitted=providers._pack("test",payload)
    packed=json.loads(text)
    assert estimate<=7100 and packed["articles"]==payload["articles"] and packed["context"]["sector_mechanisms"]
    assert omitted and payload["context"]["related"][1]["excerpt"].startswith("y")

def test_priority_and_aging(clock):
    a,=lc.archive_articles([dict(title="Apple conference agenda",published_at=clock.isoformat(),source="Wire")])
    b,=lc.archive_articles([dict(title="NVIDIA bankruptcy filing",published_at=clock.isoformat(),source="Wire")])
    job,event=ne.claim_job()
    assert event["id"]==b
    assert ne.finish(job,{"status":"controlled"})
    old=store.get_record(ne.JOBS,store.get_record(ne.EVENTS,a)["revision"])
    store.archive(ne.JOBS,{old["id"]:dict(old,created_at=(clock-timedelta(hours=30)).isoformat())})
    c,=lc.archive_articles([dict(title="Fed emergency rate decision",published_at=clock.isoformat(),source="Wire")])
    job,event=ne.claim_job()
    assert event["id"]==a
    assert ne.queue_report()["active"]==2
