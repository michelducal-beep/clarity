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
