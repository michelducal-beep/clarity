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
    assert (
        client.get("/live/portfolio").json()["quotes"]["NVDA"]["error"]
        == "rate_limited"
    )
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


def test_prior_fx_only(client, monkeypatch):
    calls = []

    async def fetch(url, params):
        calls.append(url)
        assert url.endswith("/PLNUSD.FOREX")
        assert params["to"] == "2024-01-07"
        return [
            {"date": "2024-01-08", "close": 9},
            {"date": "2024-01-05", "close": 0.25},
        ]

    monkeypatch.setenv("EODHD_API_KEY", "fixture")
    monkeypatch.setattr(m.providers, "fetch", fetch)
    path = "/live/fx?currency=PLN&at=2024-01-08T10:00:00Z"
    result = client.get(path).json()
    assert result["fx_usd"] == 0.25 and result["session"] == "2024-01-05"
    assert client.get(path).json() == result and len(calls) == 1
    assert client.get(path[:-1]).status_code == 422
    assert client.get(path.replace("PLN", "USD")).status_code == 422


def test_network_probe_isolated(client, monkeypatch):
    import asyncio
    import runpy
    from pathlib import Path
    import live_features
    import os

    original = os.environ["CLARITY_DB"]

    async def gateway(url, params, *args):
        t = int(m.now().timestamp())
        if url.endswith("/quote"):
            return dict(
                symbol="NVDA",
                close="105",
                currency="USD",
                timestamp=t,
                is_market_open=False,
                mic_code="XNAS",
            )
        if url.endswith("simple/price"):
            return {"bitcoin": dict(usd=80000, last_updated_at=t)}
        raise AssertionError(url)

    async def analyze(weights, registry):
        return dict(
            status="success",
            observations=200,
            metrics={"volatility": 0.5},
            assets=list(weights),
        )

    monkeypatch.setattr(m.providers, "fetch", gateway)
    monkeypatch.setattr(live_features, "analyze", analyze)
    probe = runpy.run_path(
        str(Path(__file__).resolve().parents[2] / "tests" / "probe_market.py")
    )
    with monkeypatch.context() as context:
        for key in [
            "DATABASE_URL",
            "CLARITY_DB",
            "CLARITY_TOKEN",
            "LIVE_REFRESH_MINUTES",
            "NEWS_INTERVAL_MINUTES",
        ]:
            context.setenv(key, os.environ.get(key, ""))
        assert asyncio.run(probe["main"]()) == dict(
            NVDA="success", BTC="success", valuation="success", risk="success"
        )
        assert os.environ["CLARITY_DB"] != original
        assert not Path(os.environ["CLARITY_DB"]).exists()
    assert client.get("/live/portfolio").json()["trades"] == []


def test_stress_contract(client, monkeypatch):
    from market_stress import price_stress
    from stress_analogues import stress_analogues

    prices = [100 + i % 7 + i / 10 for i in range(500)]
    for item in stress_analogues(prices, 5, 25)["matches"]:
        i = item["index"]
        assert item["distance"] == abs(
            price_stress(prices)["score"]
            - price_stress(prices[i - 272 : i + 1])["score"]
        )
    bars = {
        str(m.now().date() - dt.timedelta(days=i)): dict(price=100)
        for i in range(1, 365)
    }

    async def history(source,symbol,today,*args):
        return dict(bars=bars,source=source,symbol=symbol,retrieved=m.now().isoformat()), False

    monkeypatch.setattr(live.live_features, "history", history)
    path = "/live/stress?asset_id=BTC"
    data = client.get(path).json()
    assert data["price_stress"]["score"] == 50
    assert data["historical_reactions"]["5"]["median_pct"] == 0
    assert data["historical_reactions"]["60"]["status"] == "insufficient_sample"
    del bars[sorted(bars)[100]]
    assert client.get(path).json()["reason"] == "calendar_gap"


def test_targeted_sec_beyond_preview(client, monkeypatch):
    monkeypatch.setenv("SEC_USER_AGENT", "fixture")

    async def gateway(*args):
        return dict(
            fields=["cik", "name", "ticker", "exchange"],
            data=[
                [10000 + i, "Example " + str(i), "EX" + str(i), "Nasdaq"]
                for i in range(160)
            ],
        )

    monkeypatch.setattr(m.providers, "fetch", gateway)
    rows = client.get("/live/search?q=EX151&kind=sec").json()["items"]
    assert len(rows) == 1 and rows[0]["providers"]["sec"] == "10151"
    assert client.get("/live/search?q=EX151").json()["items"][0]["id"] == rows[0]["id"]
    assert len(store.records("profiles")) == 1


def test_verified_listing_lifecycle(client, monkeypatch):
    stamp = m.now() - dt.timedelta(days=2)

    async def quote(a):
        return dict(
            asset_id=a["id"],
            observed_at=m.now().isoformat(),
            retrieved_at=m.now().isoformat(),
            market="open",
            fx_at=None,
            price_usd=10,
            source="fixture",
        )

    monkeypatch.setattr(m, "request", quote)
    url = "/live/quote?asset_id=NVDA"
    assert client.get(url).json()["status"] == "success"
    data = dict(
        asset_id="NVDA",
        previous="NVDA",
        ticker="NEWX",
        identity="US67066G1040",
        status="active",
        effective=stamp.isoformat(),
        evidence="issuer notice",
    )
    endpoint = "/live/listing-events"
    assert client.post(endpoint, json=dict(data, identity="bad")).status_code == 422
    assert client.post(endpoint, json=dict(data, ticker="AAPL")).status_code == 409
    assert client.post(endpoint, json=data).json()["status"] == "recorded"
    assert client.post(endpoint, json=data).json()["status"] == "unchanged"
    assert client.get("/live/search?q=NEWX").json()["items"][0]["id"] == "NVDA"
    assert client.get(url).json()["status"] == "success"
    data.update(
        previous="NEWX",
        status="delisted",
        effective=(stamp + dt.timedelta(days=1)).isoformat(),
    )
    assert client.post(endpoint, json=data).status_code == 200
    assert client.get(url).json()["error"] == "inactive"
    assert len(client.get(endpoint + "?asset_id=NVDA").json()["events"]) == 2


def test_preview_is_explicit_and_needs_auth(monkeypatch, tmp_path):
    import boundary
    from fastapi import FastAPI

    host = "clarity.example.ts.net"
    origin = "https://clarity-git-develop-clarity-1cc0.vercel.app"
    monkeypatch.setenv("CLARITY_PRIVATE_HOST", host)
    monkeypatch.setenv("CLARITY_FRONTEND_ORIGIN", origin)
    app = FastAPI()
    boundary.install(app)
    with TestClient(app, base_url="https://" + host) as c:
        headers = {
            "origin": origin,
            "access-control-request-method": "POST",
            "access-control-request-headers": "authorization,content-type",
        }
        assert (
            c.options("/live/trades", headers=headers).headers[
                "access-control-allow-origin"
            ]
            == origin
        )
        assert c.get("/live/portfolio", headers=headers).status_code == 401
        headers["origin"] += ".invalid"
        assert c.options("/live/trades", headers=headers).status_code == 400
        assert c.get("/live/portfolio", headers=headers).status_code == 403


def test_outbox_commits_with_alert_or_rolls_back(client, monkeypatch):
    client.post("/live/alerts", json=dict(enabled=True, quiet_from=0, quiet_until=0))
    store.archive("push:main", {"test": dict(id="test")})
    event = dict(
        published=m.now().isoformat(),
        symbols=["BTC"],
        id="x",
        source="fixture",
        importance=0.75,
        title="event",
        category="rates",
    )
    enqueue = live.push.enqueue

    def fail(*args):
        enqueue(*args)
        raise RuntimeError("interrupted")

    with monkeypatch.context() as patch:
        patch.setattr(live.push, "enqueue", fail)
        with pytest.raises(RuntimeError):
            live.notify("main", [event])
    assert not store.records("live_alerts:main")
    assert not store.records("push_status:main")
    assert live.notify("main", [event])
    assert store.get_record("push_status:main", "test")["pending"]
    assert len(store.records("live_alerts:main")) == 1


def test_exchange_route(client, monkeypatch):
    entries = {
        "NVDA": dict(kind="equity", mic="XNAS", ticker="NVDA"),
        "B": dict(kind="equity", mic="XNYS", ticker="B"),
        "C": dict(kind="crypto"),
    }
    monkeypatch.setattr(m, "registry", lambda: entries)
    assert client.post("/live/trades", json=purchase()).status_code == 200
    action = dict(
        uid="ex",
        parent_id="NVDA",
        asset_id="C",
        quantity="0.5",
        kind="exchange",
        broker_ref="evt-1",
        cost_percent="100",
        at="2025-01-04T11:00:00Z",
    )
    assert client.post("/live/trades", json=action).status_code == 422
    action["asset_id"] = "B"
    assert client.post("/live/trades", json=action).status_code == 200
    assert (
        client.post("/live/trades", json=dict(action, uid="other")).status_code == 409
    )
    assert live.ledger.positions(live.ledger.trades("main")) == {"B": 0.5}


def test_local_chat_contract(client, monkeypatch):
    import json
    import portfolio_chat

    monkeypatch.setenv("OLLAMA_MODEL", "test")
    book = client.get("/live/portfolio").json()
    body = dict(question="Jaka jest wartość?", revision=book["revision"])
    assert client.post("/live/chat", json=dict(body, revision="changed")).status_code == 409
    assert client.post("/live/chat", json=dict(body, question=" ")).status_code == 422
    assert client.post("/live/chat", json=dict(body, facts={})).status_code == 422

    async def fake(model, prompt, payload, schema):
        assert model == "test"
        assert set(payload["facts"]) == {"portfel"}
        assert "trades" not in json.dumps(payload) and TOKEN not in json.dumps(payload)
        return json.dumps(dict(answer="Brak pozycji.", sources=["portfel"]))

    monkeypatch.setattr(portfolio_chat.providers, "local_completion", fake)
    result = client.post("/live/chat", json=body).json()
    assert result["sources"]["portfel"]["positions"] == 0
    assert result["answer"] == "Brak pozycji."

    async def invented(*args):
        return json.dumps(dict(answer="Niepewne", sources=["fake"]))

    monkeypatch.setattr(portfolio_chat.providers, "local_completion", invented)
    assert client.post("/live/chat", json=body).json()["answer"] is None
    monkeypatch.delenv("OLLAMA_MODEL")
    assert client.post("/live/chat", json=body).json()["status"] == "provider_unavailable"


def test_eod_fallback_is_not_live(client, monkeypatch):
    monkeypatch.setenv("EODHD_API_KEY", "fixture")
    fixed = dt.datetime(2026, 12, 16, 15, tzinfo=dt.timezone.utc)
    monkeypatch.setattr(m, "now", lambda: fixed)

    async def gateway(url, params, *args):
        if url.endswith("/quote"):
            raise m.IntegrationUnavailable("HTTP 429")
        assert url.endswith("/NVDA.US")
        assert params["to"] == "2026-12-15"
        return [
            {"date": "2026-12-16", "close": 999},
            {"date": "2026-12-14", "close": 123.62, "adjusted_close": 120},
            {"date": "2026-12-15", "close": 125, "adjusted_close": 121},
        ]

    monkeypatch.setattr(m.providers, "fetch", gateway)
    result = client.get("/live/quote?asset_id=NVDA").json()
    assert result["price_usd"] == 125
    assert result["source"] == "EODHD"
    assert result["session"] == "2026-12-15"
    assert result["status"] == "stale"
    assert result["method"] == "previous-session-close-v1"
    assert client.post("/live/trades", json=purchase()).status_code == 200
    book = client.post("/live/refresh").json()
    assert book["total_usd"] == 250
    assert book["status"] == "stale"


@pytest.mark.parametrize("count", [0, 1, 51])
def test_scheduled_news_independent_of_valuation(client, monkeypatch, count):
    import asyncio

    monkeypatch.setenv("LIVE_MONITOR_NEWS", "1")
    monkeypatch.setattr(live.ledger, "positions", lambda rows: {
        str(i): 1 for i in range(count)
    })
    calls = []

    async def unavailable(*args):
        raise RuntimeError("quote unavailable")

    async def headlines(weights, registry):
        calls.append(weights)
        return {"items": [], "status": "success"}

    async def stop(seconds):
        assert seconds == 900
        raise asyncio.CancelledError()

    monkeypatch.setattr(live, "dashboard", unavailable)
    monkeypatch.setattr(live.live_context, "headlines", headlines)
    monkeypatch.setattr(live.asyncio, "sleep", stop)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(live.scheduled(15, 50))
    assert calls == [{}]
    assert store.get_record("live_schedule", "main")["news_status"] == "success"


def test_cluster_alert_concurrent_update_without_second_push(client):
    from concurrent.futures import ThreadPoolExecutor
    client.post("/live/alerts",json=dict(enabled=True,quiet_from=0,quiet_until=0,daily_limit=3))
    row=dict(published=m.now().isoformat(),symbols=["BTC"],id="cluster",revision="r1",
             source="fixture",importance=.75,title="event",category="rates")
    with ThreadPoolExecutor(max_workers=4) as pool:
        sent=list(pool.map(lambda _:live.notify("main",[row]),range(12)))
    assert sum(bool(v) for v in sent)==1
    item,=store.records("live_alerts:main")
    client.post("/live/alerts/"+item["uid"]+"/read")
    assert not live.notify("main",[dict(row,revision="r2",importance=.90,title="updated")])
    update,=store.records("live_alerts:main")
    assert update["uid"]==item["uid"] and update["revision"]=="r2" and update["read"]


@pytest.mark.parametrize("route",["risk-validation","optimization-validation","simulation-validation"])
def test_dashboard_quantitative_validation_receipts(client,monkeypatch,route):
    import numpy as np
    from datetime import UTC,datetime,timedelta
    dates=[str(datetime.now(UTC).date()-timedelta(days=300-i)) for i in range(300)]
    panel=dict(status="success",assets=["NVDA","AAPL"],returns=np.random.default_rng(42).normal(0,.01,(300,2)).tolist(),
               dates=dates,sources={"NVDA":{"source":"controlled"},"AAPL":{"source":"controlled"}},panel_receipt="a"*64)
    async def snapshot(positions):
        assert positions=={"AAPL":1,"NVDA":1}
        return {"AAPL":{"kind":"equity"},"NVDA":{"kind":"equity"}},dict(weights={"NVDA":.4,"AAPL":.6},snapshot_id="controlled-snapshot")
    async def history(weights,available):
        assert weights=={"NVDA":.4,"AAPL":.6}
        return panel
    monkeypatch.setattr(live,"browser_snapshot",snapshot)
    monkeypatch.setattr(live,"historical_panel",history)
    path="/live/dashboard-"+route
    data={"visible_positions":{"AAPL":1,"NVDA":1}}
    assert client.post(path,json=data,headers={"Authorization":"invalid"}).status_code==401
    result=client.post(path,json=data)
    assert result.status_code==200
    report=result.json()
    assert report["status"]=="evaluated_not_certified"
    assert report["snapshot_id"]=="controlled-snapshot"
    assert report["panel_receipt"]=="a"*64
    assert report["weight_basis"]=="invested_instruments_only"
    panel["status"]="stale"
    assert client.post(path,json=data).json()["status"]=="stale"
