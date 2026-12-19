import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
import research_lab as lab


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "lab.db"))
    app = FastAPI()
    app.include_router(lab.router)
    return TestClient(app, base_url="http://testserver/research-lab/")


def test_metrics_independent():
    m = lab.metrics([0.1, -0.1, 0.2], [0, 0.1, 0.2], [[-1, 1], [0, 0.2], [0.1, 0.3]])
    assert (
        m["direction"] == 1 / 3
        and m["precision"] == 0.5
        and m["recall"] == 0.5
        and m["f1"] == 0.5
    )
    assert m["coverage"] == 2 / 3 and np.isclose(m["mae"], 0.1)
    assert np.isclose(m["rmse"], np.sqrt(0.05 / 3))


@pytest.mark.parametrize("horizon", [1, 5, 20, "1h"])
def test_walk(horizon, client):
    response = client.post(
        "demo",
        json={
            "asset": "NVDA",
            "benchmark": "SPY",
            "category": "earnings",
            "horizon": horizon,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 36 and data["source"] == "synthetic"
    assert all(r["last_label"] < r["as_of"] for r in data["trace"])


def test_no_lookahead():
    rows = lab.synthetic(5)
    forecast = lab.evaluate(rows, 20)["trace"]
    rows[-1].asset_return = 0.9
    assert lab.evaluate(rows[::-1], 20)["trace"] == forecast
    rows[0].outcome = rows[10].available
    assert lab.match(rows, rows[10]) == {"status": "insufficient_evidence", "count": 9}


def test_api(client):
    rows = [row.model_dump(mode="json") for row in lab.synthetic(5)[:40]]
    query = {k: v for k, v in rows[-1].items() if k in lab.Event.model_fields}
    assert client.post("import", json={"rows": rows[:-1]}).json()["stored"] == 39
    assert client.post("match", json=query).json()["count"] == 20
    assert client.post("record", json=query).status_code == 200
    assert client.post("record", json=query).status_code == 409
    assert len(client.get("records").json()) == 1
    assert client.post("import", json={"rows": rows}).is_success
    assert (
        client.post(
            "prospective", json=dict(category="earnings", asset="NVDA", benchmark="SPY")
        ).json()["count"]
        == 0
    )
    assert lab.for_news("NVDA", "earnings", "NVDA", lab.now())["benchmark"] == "SPY"
    assert client.post("import", json={"rows": [rows[0], rows[0]]}).status_code == 422
    assert (
        client.post(
            "import", json={"rows": [dict(rows[0], entry=rows[0]["outcome"])]}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "import", json={"rows": [dict(rows[0], verified=False)]}
        ).status_code
        == 422
    )


def test_csv_report(client):
    import csv, io

    out = io.StringIO()
    rows = [
        r.model_dump(mode="json", exclude_none=True, exclude={"mapped", "confirmed"})
        for r in lab.synthetic(5)
    ]
    w = csv.DictWriter(out, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)
    assert client.post("csv", json={"content": out.getvalue()}).json() == {
        "stored": 120
    }
    params = dict(asset="NVDA", benchmark="SPY", category="earnings")
    assert (
        client.post("report", json=params).json()["walk"]
        == client.post("demo", json=params).json()["walk"]
    )
    assert client.post("csv", json={"content": "abc,abc\n1,2"}).status_code == 422


def test_operator_review_bridge_to_verified_findings(client):
    from datetime import UTC, datetime, timedelta
    import hashlib
    import live_context as lc
    import live_features as lf
    import news_events as ne
    import observed
    import store
    import findings
    today=datetime.now(UTC).date()
    dates=[today-timedelta(days=i) for i in range(150,0,-1)]
    retrieved=datetime.now(UTC).isoformat()
    symbols=("NVDA.US","SPY.US")
    for sym in symbols:
        bars={d.isoformat():{"price":100+i*(2 if sym=="NVDA.US" else 1)}
              for i,d in enumerate(dates)}
        store.archive("live_bars",{f"{lf.VERSION}:EODHD:{sym}":dict(bars=bars,source="EODHD",
                     symbol=sym,retrieved=retrieved,version=lf.VERSION)})
    for i in range(10):
        seen=datetime.combine(today-timedelta(days=10+8*i),datetime.min.time(),UTC)
        published=seen-timedelta(hours=1)
        raw=lc._article(dict(title=f"NVDA earnings update quarter {i}",source="controlled_fixture",
                             published_at=published.isoformat()))
        # Test-only time travel: reconstruct an earlier acquisition in a
        # disposable database, not a purported real historical feed.
        raw["acquired"]=published.isoformat()
        uid,=ne.ingest([raw])
        event=store.get_record(ne.EVENTS,uid)
        key=hashlib.sha256((uid+"|NVDA").encode()).hexdigest()
        store.archive(observed.QUEUE,{key:dict(uid=key,event=uid,event_revision=event["revision"],
            asset="NVDA",symbol="NVDA.US",benchmark="SPY.US",source="EODHD",seen=seen.isoformat(),
            published=published.isoformat(),category="earnings")})
    assert observed.settle()>0
    assert not lab.load_events() and not store.records(findings.ARCHIVE)
    rows=client.get("observed?limit=500").json()["items"]
    candidates=[x for x in rows if x["horizon"]==1]
    assert len(candidates)==10
    for row in candidates:
        assert row["review_eligible"] and row["validation_status"]=="observed_unverified"
        payload=dict(observation_id=row["observation_id"],decision="approve",confirmed_by_operator=True,
                     evidence_url="https://example.test/verified-prices",
                     note="Controlled fixture: independent source-review step confirmed.")
        assert client.post("observed/review",json=dict(payload,confirmed_by_operator=False)).status_code==422
        r=client.post("observed/review",json=payload)
        assert r.status_code==200,r.text
        assert r.json()["status"]=="approved_observed_returns"
        assert client.post("observed/review",json=payload).json()==r.json()
        assert client.post("observed/review",json=dict(payload,decision="reject")).status_code==409
    assert len(lab.load_events())==10
    import news_calibration as calibration
    target=dict(id="new",category="earnings",title="NVDA earnings update")
    report=calibration.reviewed_joint(target,{"NVDA":1.0},1,datetime.now(UTC))
    assert report["sample"]==10
    assert all(phase["evaluated"]==0 for phase in report["phases"].values())
    hit=findings.retrieve(datetime.now(UTC),["NVDA"],"earnings")
    assert len(hit)==1 and hit[0]["sample"]==10
    assert all(r["validation_status"]=="observed_unverified" for r in observed.event_outcomes(candidates[0]["event"]))


def test_review_declines_unprovenanced_outcome(client):
    import observed,store
    key="a"*64+":1"
    store.archive(observed.DONE,{key:dict(uid="a"*64,event="unknown",horizon=1,
             review_eligible=False,validation_status="observed_unverified")})
    payload=dict(observation_id=key,decision="approve",confirmed_by_operator=True,
                 evidence_url="https://example.test/price-review",note="No trustworthy provenance is available.")
    assert client.post("observed/review",json=payload).status_code==422
    r=client.post("observed/review",json=dict(payload,decision="reject"))
    assert r.status_code==200 and r.json()["status"]=="rejected"
    assert not lab.load_events()


def test_observed_review_requires_private_boundary(client, monkeypatch):
    from main import app
    monkeypatch.setenv("CLARITY_TOKEN", "test-token-for-boundary-" + "0"*32)
    with TestClient(app) as secured:
        assert secured.get("/research-lab/observed").status_code == 401
        assert secured.post("/research-lab/observed/review",json={}).status_code == 401
        headers={"Authorization":"Bearer test-token-for-boundary-"+"0"*32}
        assert secured.get("/research-lab/observed",headers=headers).status_code == 200
        assert secured.post("/research-lab/observed/review",headers=headers,json={}).status_code == 422
