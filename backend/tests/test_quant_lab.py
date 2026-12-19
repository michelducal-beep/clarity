import numpy as np
from quant import diagnostics
from quant_lab import Plan, project, router
from fastapi import FastAPI
from fastapi.testclient import TestClient
from market_data import aligned_returns
from datetime import date, timedelta
import pytest

app = FastAPI()
app.include_router(router)
client = TestClient(app)


def test_collinear():
    x = np.tile([-0.01, 0.01], 50)
    r = np.stack([x, x, -x], axis=1)
    d = diagnostics([0.25, 0.25, 0.5], r)
    assert d["effective"] is None
    assert d["es"] == 0
    assert d["beta"] == 0
    assert len(d["clusters"]) == 2
    assert abs(d["estimates"]["sample"]) < 1e-9


def test_independent_and_loss():
    x = np.tile([-0.05, 0.05, -0.05, 0.05], 25)
    y = np.tile([0.01, 0.01, -0.01, -0.01], 25)
    d = diagnostics([1 / 6, 5 / 6], np.stack([x, y], axis=1))
    assert np.isclose(d["effective"], 2)
    assert np.isclose(d["beta"], 1 / 6)
    s = diagnostics([1], x[:, None])
    assert np.isclose(s["es"], 0.05) and np.isclose(s["var"], 0.05)
    assert np.isclose(s["drawdown"], 0.95 * (0.95 * 1.05) ** 49 - 1)
    assert np.isclose(s["estimates"]["sample"], 0.05 * np.sqrt(80 / 79 * 252))


def test_flat_and_wrong_shape():
    body = dict(weights=[1], returns=[[0]] * 60)
    d = client.post("/lab/risk", json=body).json()
    assert d["beta"] is None and d["clusters"] is None and d["effective"] is None
    assert (
        client.post("/lab/risk", json=dict(body, weights=[0.5, 0.5])).status_code == 422
    )
    assert (
        client.post(
            "/lab/future", json=dict(body, initial=10, target=[1], block=61)
        ).status_code
        == 422
    )


def test_flow():
    p = Plan(
        weights=[1],
        target=[1],
        initial=100,
        extra=100,
        returns=[[0]] * 60,
        flow=10,
        inflation=0.1,
    )
    result = project(p)
    assert np.allclose(result["history"][0]["real"][0], 200)
    assert np.allclose(result["history"][0]["real"][1], 320 / 1.1)
    assert project(p.model_copy(update={"flow": -10}))["depleted"] == [500, 0]


def test_reproducibility():
    p = Plan(
        weights=[0.5, 0.5],
        target=[0.5, 0.5],
        initial=5000,
        returns=np.random.default_rng(42).normal(0, 0.01, (252, 2)).tolist(),
        rebalance=3,
    )
    x = project(p)
    assert x == project(p)
    a, b = x["history"][0]["real"]
    assert a == b and a == sorted(a)


def test_quality():
    dates = [(date(2024, 1, 1) + timedelta(days=i)).isoformat() for i in range(60)]
    prices = {k: 10 for k in dates}
    prices[dates[25]] = 20
    assert aligned_returns({"x": prices}, dates[35])["quality"]["moves_over_30pct"] == 2
    assert len(aligned_returns({"x": prices}, dates[35])["returns"]) == 35
    with pytest.raises(ValueError):
        aligned_returns(
            {
                "x": {
                    (date(2024, 1, 1) + timedelta(days=i * 7)).isoformat(): 10
                    for i in range(60)
                }
            }
        )


def test_explicit_stress_api_not_calibrated():
    body=dict(weights=[.5,.5],factors=["equity","rates"],units=["fraction","fraction"],
              exposures=[[1,0],[0,2]],bounds=[[-.2,0],[-.06,0]],assumption_note="Controlled factor assumptions only")
    response=client.post("/lab/stress-scenario",json=dict(body,shocks=[-.08,-.06]))
    assert response.status_code==200
    assert response.json()["portfolio_return"]==pytest.approx(-.1)
    assert response.json()["status"]=="hypothetical_only"
    reverse=client.post("/lab/reverse-stress",json=dict(body,scales=[.1,.1],target_loss=.2))
    assert reverse.status_code==200 and reverse.json()["status"]=="infeasible"
    assert client.post("/lab/stress-scenario",json=dict(body,shocks=[-.1,-.1])).status_code==422
    assert client.post("/lab/stress-scenario",json=dict(body,units=["fraction"],shocks=[-.08,-.06])).status_code==422
