import asyncio
from datetime import datetime, UTC, timedelta
import pytest
import factory as f
import store
from fastapi.testclient import TestClient
import main


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "db"))
    monkeypatch.setenv("CLARITY_TOKEN", "T" * 40)
    return TestClient(main.app, headers={"Authorization": "Bearer " + "T" * 40})


def test_build(client, monkeypatch):
    root = "/live/factory/"
    assert (
        client.get(root + "status", headers={"Authorization": "wrong"}).status_code
        == 401
    )
    seed = client.post(root + "plan", json={"seed": True, "limit": 130}).json()
    assert len(seed["jobs"]) == 131
    proposal = client.post(root + "plan", json=dict(assets=["NVDA"])).json()
    assert not f.state()
    request = dict(proposal["scope"], approved=True, digest=proposal["digest"])
    assert client.post(root + "start", json=dict(request, budget=30)).status_code == 409
    assert client.post(root + "start", json=request).status_code == 200
    assert client.post(root + "start", json=request).status_code == 409
    client.post(root + "control/pause")
    assert not asyncio.run(f.step())
    client.post(root + "control/resume")
    today = datetime.now(UTC)
    bars = {
        str(today.date() - timedelta(days=i)): dict(price=100 + i)
        for i in range(1, 111)
    }
    store.archive(
        "live_bars",
        {
            f.lf.VERSION + ":EODHD:NVDA.US": dict(
                bars=bars, source="EODHD", symbol="NVDA.US", retrieved=today.isoformat()
            )
        },
    )
    with pytest.raises(f.transport.IntegrationUnavailable):
        f.charge()
    assert asyncio.run(f.step())
    assert asyncio.run(f.step())
    report = client.get(root + "status").json()
    assert report["run"]["status"] == "done" and report["observations"] == 110
    assert report["fear"] == 1 and report["run"]["spent"] == 0
    assert (
        client.get(root + "cards", params=dict(q="NVDA", at=today.isoformat())).json()
        == []
    )
    assert (
        client.get(root + "cards", params=dict(q="NVDA")).json()[0]["prices"]["count"]
        == 110
    )


def test_attempt_limit(client):
    f.save(dict(status="running", spent=0, scope=dict(budget=1)))
    f.charge()
    with pytest.raises(f.transport.IntegrationUnavailable):
        f.charge()
    assert f.state()["spent"] == 1


def test_no_false_promotion_and_drift(client):
    assert f.validate() == dict(groups=0, models=[])
    diagnostic = f.drift(
        dict(
            validation=dict(mae=0.02),
            test=dict(mae=0.03, zero_mae=0.04, median_mae=0.025),
        )
    )
    assert diagnostic["review"] and not diagnostic["beats_baselines"]


def test_cards_are_point_in_time(client):
    now = datetime.now(UTC)
    card = dict(asset="A", prices={}, version="card-1", status="partial")
    store.archive(
        f.VERSIONS,
        {
            str(n): dict(
                card, digest=str(n), available=(now + timedelta(days=n)).isoformat()
            )
            for n in [-2, -1, 1]
        },
    )
    assert f.context(["A"], now)["A"]["digest"] == "-1"
    assert f.context(["A"], now - timedelta(days=3)) == {}
