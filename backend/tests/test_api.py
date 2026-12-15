from datetime import date, timedelta

import main
import numpy as np
import pipeline
import pytest
import store
from fastapi.testclient import TestClient
from impact import event_study


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "test.sqlite3"))
    monkeypatch.setenv("CLARITY_TOKEN", "T" * 40)
    return TestClient(main.app, headers={"Authorization": "Bearer " + "T" * 40})


def test_auth_and_snapshot(client, monkeypatch):
    assert TestClient(main.app).get("/snapshots").status_code == 401
    assert client.get("/snapshots").json()["trades"] is None
    data = {"trades": [dict(id="NVDA", quantity=2, at="Import")]}
    assert client.post("/snapshots", json=data).status_code == 200
    assert client.get("/snapshots").json() == data
    data["trades"][0]["quantity"] = -1
    assert client.post("/snapshots", json=data).status_code == 422
    monkeypatch.delenv("CLARITY_TOKEN")
    assert client.get("/status").status_code == 401


def test_missing(client, monkeypatch):
    for k in (
        "MARKETAUX_API_KEY",
        "EODHD_API_KEY",
        "OLLAMA_MODEL",
        "TWELVE_DATA_API_KEY",
        "COINGECKO_API_KEY",
    ):
        monkeypatch.delenv(k, raising=False)
    assert client.get("/news").status_code == 503
    assert client.get("/quotes").status_code == 503
    assert client.post("/news/extract", json={"text": "abc"}).status_code == 503
    assert (
        client.post("/research", json={"assets": ["SPY"], "weights": [1]}).status_code
        == 503
    )


def test_risk(client):
    data = {"weights": [1], "returns": [[0.0]] * 30}
    assert client.post("/risk/advanced", json=data).json()["risk_contribution"] is None
    assert client.post("/risk", json=data).json()["correlation"] == [[None]]
    assert (
        client.post("/future", json=dict(data, initial=100, paths=5, days=3)).json()[
            "quantiles"
        ][0]
        == [100] * 3
    )
    assert (
        client.post(
            "/simulate", json=dict(data, new_returns=[0], allocation=0.1)
        ).status_code
        == 422
    )
    data["returns"][1] = [0, 0]
    assert client.post("/risk/advanced", json=data).status_code == 422
    assert (
        client.post("/demo/risk", json={"assets": ["BTC"], "weights": [1]}).json()[
            "result"
        ]["observations"]
        == 504
    )


def test_research_fx(client, monkeypatch):
    async def mock(symbol, start, end):
        return [
            dict(
                date=str(date.today() - timedelta(days=i + 1)),
                adjusted_close=100,
                close=4 + i / 100,
            )
            for i in range(50)
            if i != 4 or symbol == "SPY.US"
        ]

    monkeypatch.setattr(pipeline, "eod_history", mock)
    x = client.post("/research", json=dict(assets=["SPY"], weights=[1])).json()
    assert x["result"]["observations"] == 48
    assert x["result"]["volatility"] > 0
    assert list(store.records("prices")[0]["series"].values()).count(400) == 1


def test_news_graph(client, monkeypatch):
    row = dict(title="NVDA reports", published_at="2025-01-01T10:00:00Z")

    async def mock():
        return {"data": [row, row, {}]}

    monkeypatch.setattr(pipeline, "news", mock)
    edge = dict(
        source="NVDA",
        target="SPY",
        relationship="fixture",
        evidence="demo only",
        observed_at="2024-01-01T00:00:00Z",
        verified=True,
    )
    assert client.post("/graph", json=[edge]).status_code == 200
    client.post(
        "/graph", json=[dict(edge, target="GLD", observed_at="2026-01-01T00:00:00Z")]
    )
    result = client.post("/feed", json=dict(weights=[0.5, 0.5, 0, 0, 0, 0])).json()
    assert (
        len(result) == 1
        and result[0]["assets"] == ["NVDA", "SPY"]
        and result[0]["score"] == 75
    )
    assert len(store.records("news")) == 1


def test_model(client, monkeypatch):
    async def model(t):
        return '{"summary":"test","event_type":"report","mentioned_assets":["NVDA"],"evidence":"NVDA"}'

    monkeypatch.setattr("newsroom.local_ai", model)
    assert client.post("/news/extract", json={"text": "NVDA report"}).status_code == 200
    assert client.post("/news/extract", json={"text": "fake"}).status_code == 502


def test_holdout(client):
    r = np.zeros(200)
    a = event_study(r, r, range(0, 200, 7))
    r[160:] = 0.04
    b = event_study(r, np.zeros(200), range(0, 200, 7))
    assert a["median"] == b["median"] == 0 and b["mae"] > 0
    assert client.get("/studies/2").json()["status"] == "insufficient_evidence"


def test_imports(client):
    proof = dict(
        evidence="fixture source", verified=True, observed_at="2024-01-01T10:00:00Z"
    )
    assert client.get("/overlap").json()["overlap"] is None
    for fund, w in [("SPY", 0.6), ("VWCE", 0.2)]:
        assert client.post(
            "/holdings", json=dict(proof, fund=fund, weights={"a": w, "b": 1 - w})
        ).is_success
    assert np.isclose(client.get("/overlap").json()["overlap"], 0.6)
    rows = [
        dict(
            proof,
            index=0,
            observed_at=f"2024-{i:02}-01T10:00:00Z",
            outcome_date=f"2024-{i:02}-09",
            asset_return=0.02,
            benchmark_return=0.01,
        )
        for i in range(1, 11)
    ]
    assert client.post("/outcomes", json=rows).json()["stored"] == 10
    assert client.get("/analogues/0?as_of=2024-10-09").json()["count"] == 9
    assert client.get("/analogues/0?as_of=2024-10-10").json()["median"] == 0.01


def test_official(client, monkeypatch):
    import providers

    async def fetch(url, *args, **kwargs):
        if "fred" in url:
            return b"date,DFF\n2025-01-01,3.5"
        return b"<rss><channel><item><title>AAPL</title><pubDate>Wed, 01 Jan 2025 08:00:00 +0100</pubDate></item></channel></rss>"

    monkeypatch.setattr(providers, "fetch", fetch)
    assert client.get("/fred").json()["percent"] == 3.5
    assert (
        client.post("/ecb", json={"weights": [0, 0, 0, 0, 0, 1]}).json()[0]["score"]
        == 100
    )


def test_fx_valuation(client, monkeypatch):
    async def mock(symbol, start, end):
        return [
            dict(
                date=str(date.today() - timedelta(days=i + 1)),
                adjusted_close=99 + i,
                close=4 if "FOREX" in symbol else 100,
            )
            for i in range(40)
        ]

    monkeypatch.setattr(pipeline, "eod_history", mock)
    x = client.post(
        "/research", json=dict(assets=["SPY", "GLD"], weights=[0.5, 0.5], units=[3, 1])
    ).json()
    assert x["valuation"] == 1600 and x["weights"] == [0.75, 0.25]


def test_archived_notifications(client, monkeypatch):
    async def news():
        return {
            "data": [dict(title="NVDA reports", published_at="2025-01-01T00:00:00Z")]
        }

    monkeypatch.setattr(pipeline, "news", news)
    body = {"weights": [0, 1, 0, 0, 0, 0]}
    client.post("/feed", json=body)
    assert client.post("/notifications", json=body).json() == []
    for year, w in [(2024, 0.2), (2026, 0.6)]:
        client.post(
            "/holdings",
            json=dict(
                fund="SPY",
                observed_at=f"{year}-01-01T00:00:00Z",
                verified=True,
                evidence="test data",
                weights={"NVDA": w, "AAPL": 1 - w},
            ),
        )
    assert client.post("/notifications", json=body).json()[0]["score"] == 10


def test_ollama_transport(client, monkeypatch):
    import httpx, json, providers

    original = httpx.AsyncClient
    monkeypatch.setenv("OLLAMA_MODEL", "fixture")
    monkeypatch.setenv("OLLAMA_URL", "http://127.0.0.1:11434")
    store.archive(
        "news",
        {"1": {"title": "NVDA reports prior quarter", "published": "2024-01-01"}},
    )

    def respond(request):
        body = json.loads(request.content)
        assert body["format"]["additionalProperties"] is False
        assert "evidence" in body["format"]["required"]
        assert request.url.path == "/api/chat" and body["model"] == "fixture"
        assert json.loads(body["messages"][1]["content"])["context"] == [
            "NVDA reports prior quarter"
        ]
        return httpx.Response(
            200,
            json={
                "message": {
                    "content": json.dumps(
                        dict(
                            summary="Test",
                            event_type="report",
                            mentioned_assets=["NVDA"],
                            evidence="NVDA",
                        )
                    )
                }
            },
        )

    monkeypatch.setattr(
        providers.httpx,
        "AsyncClient",
        lambda **kw: original(transport=httpx.MockTransport(respond), **kw),
    )
    assert (
        client.post("/news/extract", json={"text": "NVDA reports revenue"}).json()[
            "status"
        ]
        == "unverified_extraction"
    )
