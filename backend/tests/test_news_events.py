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
