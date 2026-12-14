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

    monkeypatch.setattr(main, "local_ai", model)
    assert client.post("/news/extract", json={"text": "NVDA report"}).status_code == 200
    assert client.post("/news/extract", json={"text": "fake"}).status_code == 502


def test_holdout(client):
    r = np.zeros(200)
    a = event_study(r, r, range(0, 200, 7))
    r[160:] = 0.04
    b = event_study(r, np.zeros(200), range(0, 200, 7))
    assert a["median"] == b["median"] == 0 and b["mae"] > 0
    assert client.get("/studies/2").json()["status"] == "insufficient_evidence"
