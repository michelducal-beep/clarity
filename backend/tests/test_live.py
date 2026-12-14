import datetime as dt
import pytest
from fastapi.testclient import TestClient

import live
import live_market as m
import main
import store

TOKEN = "fixture_" * 6


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "live.sqlite3"))
    monkeypatch.setenv("CLARITY_TOKEN", TOKEN)
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "test-only")
    monkeypatch.setenv("COINGECKO_API_KEY", "test-only")
    monkeypatch.setenv("LIVE_REFRESH_MINUTES", "0")
    monkeypatch.setenv("NEWS_INTERVAL_MINUTES", "0")
    with TestClient(main.app, headers={"Authorization": "Bearer " + TOKEN}) as c:
        yield c


def purchase(asset="NVDA", qty="2", uid="buy1"):
    return dict(
        uid=uid,
        asset_id=asset,
        at="2025-01-03T11:00:00Z",
        kind="buy",
        quantity=qty,
        price="90",
        fee=1,
    )


def test_market_round_trip(client, monkeypatch):
    calls = []

    async def gateway(url, params, *args):
        calls.append(url)
        timestamp = int(m.now().timestamp())
        if url.endswith("/quote"):
            return dict(
                symbol="NVDA",
                close="105",
                currency="USD",
                timestamp=timestamp,
                is_market_open=False,
                mic_code="XNAS",
            )
        if url.endswith("/search"):
            return {"coins": [dict(id="ethereum", symbol="eth", name="Ethereum")]}
        if url.endswith("simple/price"):
            assert params["ids"] == "ethereum"
            return {"ethereum": dict(usd=2000, last_updated_at=timestamp)}
        raise AssertionError(url)

    monkeypatch.setattr(m.providers, "fetch", gateway)
    assert (
        client.get("/live/portfolio", headers={"Authorization": "invalid"}).status_code
        == 401
    )
    assert client.get("/live/search?q=nvda").json()["items"][0]["id"] == "NVDA"
    eth = client.get("/live/search?q=eth&kind=crypto").json()["items"][0]["id"]
    assert client.post("/live/trades", json=purchase("fake")).status_code == 404
    for data in [purchase(), purchase(eth, "0.1", "buy2")]:
        assert client.post("/live/trades", json=data).status_code == 200
    assert client.get("/live/portfolio").json()["total_usd"] is None
    data = client.post("/live/refresh").json()
    assert data["total_usd"] == 410
    assert data["unrealized_usd"] == 219
    assert data["quotes"]["NVDA"]["market"] == "closed"
    assert data["weights"][eth] == pytest.approx(200 / 410)
    assert client.post("/live/refresh").json()["nav"][-1]["value"] == 410
    assert len(calls) == 3
    assert store.latest() is None
    assert (
        client.post("/live/explain", json=dict(mode="claude", uid="abc")).status_code
        == 403
    )
    assert (
        client.post(
            "/live/explain", json=dict(mode="claude", uid="abc", consent=1)
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/live/simulate", json=dict(asset_id=eth, amount_usd=50, funding="cash")
        ).status_code
        == 422
    )


def test_stale_and_rate_limit(client, monkeypatch):
    observed = m.now() - dt.timedelta(hours=3)

    async def quote(a):
        return dict(
            asset_id=a["id"],
            price_usd=17,
            market="open",
            fx_at=None,
            observed_at=observed.isoformat(),
            retrieved_at=observed.isoformat(),
        )

    monkeypatch.setattr(m, "request", quote)
    client.post("/live/trades", json=purchase())
    assert client.post("/live/refresh").json()["status"] == "stale"

    async def blocked(a):
        raise m.IntegrationUnavailable("HTTP 429")

    monkeypatch.setattr(m, "request", blocked)
    data = client.post("/live/refresh").json()
    assert data["status"] == "stale" and data["total_usd"] == 34
    assert data["quotes"]["NVDA"]["error"] == "rate_limited"
    assert client.post("/live/risk").status_code == 409
    assert client.get("/live/quote?asset_id=BTC").json()["price_usd"] is None


def test_fx_collision(client, monkeypatch):
    async def gateway(url, params, *args):
        if url.endswith("symbol_search"):
            return dict(
                data=[
                    dict(
                        symbol="ABC",
                        mic_code=mic,
                        currency="EUR",
                        instrument_name="ABC",
                        instrument_type="Common Stock",
                    )
                    for mic in ("XPAR", "XETR")
                ]
            )
        fx = params["symbol"] == "EUR/USD"
        return dict(
            symbol=params["symbol"],
            mic_code="XETR",
            currency="EUR",
            close=1.1 if fx else 10,
            timestamp=int(m.now().timestamp()),
            is_market_open=True,
        )

    monkeypatch.setattr(m.providers, "fetch", gateway)
    keys = [
        x["id"] for x in client.get("/live/search?q=abc&kind=equity").json()["items"]
    ]
    assert len(set(keys)) == 2
    assert client.get("/live/quote?asset_id=TD:XPAR:ABC").json()["status"] == "missing"
    assert client.get("/live/quote?asset_id=TD:XETR:ABC").json()["price_usd"] == 11


def test_alert_limits(client):
    client.post(
        "/live/alerts",
        json=dict(enabled=True, quiet_from=0, quiet_until=0, daily_limit=1),
    )
    row = dict(
        published=m.now().isoformat(),
        symbols=["BTC"],
        id="x",
        source="fixture",
        importance=0.25,
        title="event",
        category="rates",
    )
    for _ in range(2):
        live.notify("main", [row, dict(row, id="y", category="other", importance=0.5)])
    alerts = client.get("/live/alerts").json()["items"]
    assert len(alerts) == 1 and alerts[0]["event"] == "y"
    assert client.post("/live/alerts/" + alerts[0]["uid"] + "/read").json()["items"][0][
        "read"
    ]
