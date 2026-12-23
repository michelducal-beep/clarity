"""Private API through the actual context/tool bridge, with no external services."""
from fastapi.testclient import TestClient
import pytest
import live
import main

REAL_RECENT_ITEMS = live.live_context.recent_items
REAL_EXPLAIN = live.live_context.explain
REAL_ANALYZE = live.live_features.analyze


@pytest.fixture
def ask(monkeypatch, tmp_path):
    token = "test-only" * 6
    monkeypatch.setenv("CLARITY_TOKEN", token)
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "chat.sqlite3"))
    monkeypatch.setenv("DATABASE_URL", "")

    async def dashboard(book):
        return dict(status="success", weights={"SECRET": 1.0}, revision="v1",
                    holdings=[{}], total_usd=999, as_of="2026-01-05")

    async def quotes(ids):
        prices = {"NVDA": (100, "success"), "AAPL": (50, "success"),
                  "BTC": (25, "stale"), "BAD": (-1, "success")}
        return {"quotes": {k: dict(price_usd=prices[k][0], status=prices[k][1],
                                   source="fixture", observed_at="2026-01-05")
                           for k in ids.split(",") if k in prices}}

    async def risk(weights, assets, after=None):
        report = {"status": "success", "assets": sorted(weights), "metrics": {"weights": weights}}
        if after is not None:
            report["after"] = {"metrics": {"weights": after}}
        return report

    async def event(uid, weights, assets, mode):
        return dict(context=dict(event=dict(title="fixture", exposure=weights.get("AAPL")),
                                 historical_data={}), local_summary="fixture")

    async def inspect(req, facts, tool, assets):
        return dict(sources=facts, allowed=assets, risk=await tool("portfolio_risk", []))

    monkeypatch.setattr(live, "dashboard", dashboard)
    monkeypatch.setattr(live, "dashboard_quotes", quotes)
    monkeypatch.setattr(live.market, "registry", lambda: {"SECRET": {}, "BAD": {}})
    monkeypatch.setattr(live.live_context, "recent_items", lambda *_: [])
    monkeypatch.setattr(live.live_context, "explain", event)
    monkeypatch.setattr(live.portfolio_chat, "snapshot", lambda *_: None)
    monkeypatch.setattr(live.live_features, "analyze", risk)
    monkeypatch.setattr(live.portfolio_chat, "answer", inspect)
    client = TestClient(main.app, client=("browser-snapshot-tests", 50000), headers={"Authorization": "Bearer " + token})

    def post(**params):
        payload = {"question": "Oceń portfel", "revision": "v1", **params}
        return client.post("/live/chat", json=payload)

    return post


def test_visible_book_scopes_event_position_and_risk(ask):
    response = ask(visible_positions={"NVDA": 2, "AAPL": 1}, event_id="e", holding="NVDA")
    assert response.status_code == 200 and "SECRET" not in response.text
    data = response.json()
    facts = data["sources"]
    book = facts["portfel_interfejsu"]
    assert data["risk"]["assets"] == ["AAPL", "NVDA"]
    assert book["total_usd"] == 250
    assert book["capital_hhi"] == pytest.approx(.68)
    assert book["weights"] == data["risk"]["metrics"]["weights"] == {"NVDA": .8, "AAPL": .2}
    assert facts["pozycja"]["weight"] == .8
    assert facts["zdarzenie"]["exposure"] == .2
    assert ask(visible_positions={"NVDA": 1}, holding="SECRET").status_code == 409


@pytest.mark.parametrize("positions", [{}, {"UNKNOWN": 1}, {"NVDA": 2, "BTC": 1},
                                      {"NVDA": 1, "UNKNOWN": 1}, {"BAD": 1}])
def test_unpriced_or_empty_never_falls_back_to_ledger(ask, positions):
    response = ask(visible_positions=positions)
    assert response.status_code == 200 and "SECRET" not in response.text
    data = response.json()
    book = data["sources"]["portfel_interfejsu"]
    assert book["total_usd"] is None and book["capital_hhi"] is None
    assert not book["weights"]
    assert book["stale"] == ("BTC" in positions)
    assert data["risk"]["status"] == "insufficient_evidence"


def test_omitted_uses_ledger_and_revision_is_checked(ask):
    assert ask().json()["sources"]["wagi"] == {"SECRET": 1}
    assert ask(revision="old").status_code == 409
    assert ask(question="Jaka jest cena BTC?").json()["status"] == "stale"


def test_standalone_scenario_uses_verified_public_prices_without_ledger(ask, monkeypatch):
    from datetime import UTC, datetime, timedelta

    calls = []

    async def blocked(*args):
        pytest.fail("public research accessed the private ledger or spot quote")

    async def history(source, symbol, today, span):
        calls.append((source, symbol, span))
        bars = {(today - timedelta(days=i)).isoformat(): {"price": 100 + i / 2} for i in range(1, 200)}
        return {"source": source, "symbol": symbol, "retrieved": datetime.now(UTC).isoformat(), "bars": bars}, False

    async def inspect(req, facts, tool, assets):
        assert not facts and set(assets) == {"BTC"}
        result = await tool("asset_scenario", ["BTC"])
        assert (await tool("investment_simulation", []))["reason"] == "portfolio_not_requested"
        return result

    monkeypatch.setattr(live, "dashboard", blocked)
    monkeypatch.setattr(live, "dashboard_quotes", blocked)
    monkeypatch.setattr(live.live_features, "history", history)
    monkeypatch.setattr(live.portfolio_chat, "answer", inspect)
    response = ask(question="Przeprowadź warunkową symulację Bitcoin na 12 miesięcy.", revision="public")
    assert response.status_code == 200
    data = response.json()
    assert data["snapshot_basis"] == "public_market"
    scenario = data["BTC"]
    assert (scenario["horizon_months"], scenario["horizon_sessions"], scenario["sample"]["daily_returns"]) == (12, 365, 198)
    assert scenario["probability_of_loss"] == 1
    assert scenario["terminal_returns"]["p90"] < 0
    assert calls == [("CoinGecko", "bitcoin", 365)]


def test_long_history_uses_one_validated_source_after_short_provider_sample(ask, monkeypatch):
    from datetime import UTC, datetime, timedelta

    calls = []

    async def history(source, symbol, today, span):
        calls.append((source, symbol, span))
        available_days = 365 if source == "EODHD" else span
        bars = {}
        for offset in range(1, available_days + 1):
            day = today - timedelta(days=offset)
            if day.weekday() < 5:
                bars[day.isoformat()] = {"price": 200 - offset / 10}
        return {"source": source, "symbol": symbol, "retrieved": datetime.now(UTC).isoformat(), "bars": bars}, False

    async def inspect(req, facts, tool, assets):
        return await tool("history", ["NVDA"])

    monkeypatch.setattr(live.live_features, "history", history)
    monkeypatch.setattr(live.portfolio_chat, "answer", inspect)
    row = ask(question="Jak zmieniała się cena NVIDIA w ostatnich trzech latach?", visible_positions={}).json()["NVDA"]
    assert row["source"] == "Twelve Data"
    assert row["windows"]["3y"]["status"] == "success"
    assert calls == [("EODHD", "NVDA.US", 1095), ("Twelve Data", "XNAS:NVDA", 1095)]

def test_followup_resolves_prior_asset_but_explicit_question_wins(ask):
    prior = ["Co sądzisz o NVIDII?"]
    result = ask(question="A jej perspektywy?", previous=prior, visible_positions={}).json()
    assert result["allowed"] == ["NVDA"]
    assert set(result["sources"]["notowania"]) == {"NVDA"}
    other = ask(question="A co z Apple?", previous=prior, visible_positions={}).json()
    assert other["allowed"] == ["AAPL"]


def test_visible_does_not_read_or_reprice_private_ledger(ask, monkeypatch):
    async def blocked(*args):
        pytest.fail("private ledger accessed for browser snapshot")

    monkeypatch.setattr(live, "dashboard", blocked)
    for extra in ({}, {"event_id": "e"}):
        r = ask(visible_positions={"NVDA": 2, "AAPL": 1}, revision="browser", **extra)
        assert r.status_code == 200 and "SECRET" not in r.text
    assert ask(question="Jaka jest cena NVDA?", visible_positions={}, revision="browser").status_code == 200


def test_history_tool_uses_adjusted_closes(ask, monkeypatch):
    from datetime import UTC, datetime, timedelta

    today = datetime.now(UTC).date()
    bars = {str(today-timedelta(days=2)): {"close": 200, "price": 100},
            str(today-timedelta(days=1)): {"close": 110, "price": 110}}

    async def history(source, symbol, today, span):
        assert (source, symbol) == ("EODHD", "NVDA.US")
        return {"bars": bars, "source": source, "symbol": symbol, "retrieved": str(today)}, False

    async def inspect(req, facts, tool, assets):
        return await tool("history", ["NVDA"])

    monkeypatch.setattr(live.live_features, "history", history)
    monkeypatch.setattr(live.portfolio_chat, "answer", inspect)
    row = ask(question="Historia NVDA", visible_positions={}).json()["NVDA"]
    assert row["method"] == "adjusted_close"
    assert row["return_fraction"] == pytest.approx(.10)
    assert row["max_drawdown"] == 0


def test_full_browser_book_still_quotes_named_external_asset(ask, monkeypatch):
    positions = {f"TEST{i}": 1 for i in range(50)}
    monkeypatch.setattr(live.market, "registry", lambda: {k: {} for k in positions})
    batches = []

    async def quotes(ids):
        batches.append(ids.split(","))
        assert len(batches[-1]) <= 50
        return {"quotes": {k: dict(price_usd=100, status="success", source="fixture")
                           for k in batches[-1]}}

    monkeypatch.setattr(live, "dashboard_quotes", quotes)
    r = ask(question="Jaka jest cena NVDA?", visible_positions=positions)
    assert r.status_code == 200 and r.json()["status"] == "verified_data"
    # Public quote must not fetch unrelated private holdings.
    assert batches == [["NVDA"]]
    batches.clear()
    r=ask(question="Oceń mój portfel i NVDA",visible_positions=positions)
    assert r.status_code==200 and [len(x) for x in batches]==[50,1]
    assert set(batches[0])==set(positions)


def test_browser_news_scope_uses_real_archive(ask, monkeypatch):
    from datetime import UTC, datetime, timedelta
    import store

    # No private ledger access. A duplicate listing and a cross-listed
    # instrument must not steal the held NASDAQ alias's exposure.
    async def blocked(*args):
        pytest.fail("private ledger accessed for browser news")

    monkeypatch.setattr(live, "dashboard", blocked)
    monkeypatch.setattr(live.market, "registry", lambda: {
        "TD:XNAS:NVDA": dict(ticker="NVDA", name="NVIDIA", kind="equity",
                             mic="XNAS", currency="USD", providers={}),
        "FOREIGN:NVDA": dict(ticker="NVDA", kind="equity", mic="XLON",
                             currency="GBP", providers={}),
    })
    monkeypatch.setattr(live.live_context, "recent_items", REAL_RECENT_ITEMS)
    monkeypatch.setattr(live.live_context, "explain", REAL_EXPLAIN)
    row = live.live_context._article(dict(title="NVDA earnings update", source="fixture",
        description="NVIDIA published quarterly earnings and discussed gross margins.",
        published_at=(datetime.now(UTC)-timedelta(hours=1)).isoformat(),
        entities=[dict(symbol="NVDA", exchange="NASDAQ")]))
    events = live.live_context.news_events
    events.ingest([row])
    event = store.get_record(events.EVENTS, row["id"])
    revision = event["revision"]
    job = store.get_record(events.JOBS, revision)
    store.archive(events.JOBS, {revision: dict(job, status="complete")})
    store.archive(events.ANALYSES, {revision: {"claims": [dict(
        kind="hypothesis", subject="NVDA", mechanism="cash_flows", article_id=row["article_id"],
        statement="Wyniki mogą zmienić oczekiwane przepływy spółki.")]}})
    r = TestClient(main.app, client=("browser-snapshot-tests", 50000), headers={
        "Authorization": "Bearer " + "test-only" * 6})
    url = "/live/dashboard-news"
    body = {"visible_positions": {"NVDA": 2, "AAPL": 1}}
    response = r.post(url, json=body)
    assert response.status_code == 200
    data = response.json()
    assert data["basis"] == "browser_weights"
    assert data["items"][0]["exposure"] == pytest.approx(.8)
    assert data["items"][0]["impact_v2"]["significance_score"] == 50
    assert data["items"][0]["impact_v2"]["portfolio_score"] == 40
    assert data["items"][0]["symbols"] == ["NVDA"]
    detail = r.post(url, json={**body, "event_id": row["id"]}).json()
    assert detail["context"]["event"]["exposure"] == pytest.approx(.8)
    missing = r.post(url, json={"visible_positions": {"BTC": 1, "NVDA": 1}}).json()
    assert missing["status"] == "insufficient_evidence"
    assert missing["items"][0]["exposure"] is None
    assert missing["items"][0]["impact_v2"]["portfolio_score_reason"] == "valuation_unavailable"
    empty = r.post(url, json={"visible_positions": {}}).json()
    assert empty["items"] == [] and empty["status"] == "no_portfolio"
    assert missing["items"][0]["relevance_status"] == "documented_link_unvalued"
    assert r.post(url, json={}).status_code == 422
    assert r.post(url, json={"visible_positions": {"NVDA": -1}}).status_code == 422
    assert TestClient(main.app, client=("browser-snapshot-tests", 50000)).post(url, json=body).status_code == 401


def test_browser_risk_contract_and_scope(ask, monkeypatch):
    async def blocked(*args):
        pytest.fail("private ledger accessed for browser risk")
    monkeypatch.setattr(live, "dashboard", blocked)
    c = TestClient(main.app, client=("browser-snapshot-tests", 50000), headers={"Authorization":"Bearer "+"test-only"*6})
    r = c.post("/live/dashboard-risk",json={"visible_positions":{"NVDA":2,"AAPL":1}})
    assert r.status_code == 200 and r.json()["basis"] == "browser_weights"
    assert r.json()["metrics"]["weights"] == {"NVDA":.8,"AAPL":.2}
    for positions in ({},{"NVDA":1,"BTC":1}):
        r=c.post("/live/dashboard-risk",json={"visible_positions":positions})
        assert r.json()["status"]=="insufficient_evidence" and "metrics" not in r.json()

@pytest.mark.parametrize("funding,amount,positions,asset,expected",[
    ("additional",50,{"NVDA":2},"AAPL",{"NVDA":.8,"AAPL":.2}),
    ("rebalance",50,{"NVDA":2},"AAPL",{"NVDA":.75,"AAPL":.25}),
    ("additional",50,{"NVDA":2},"NVDA",{"NVDA":1}),
    ("cash",50,{"NVDA":2},"AAPL","cash_usd_unverified"),
    ("rebalance",201,{"NVDA":2},"AAPL","insufficient_funds"),
    ("additional",50,{"NVDA":2,"BTC":1},"AAPL","incomplete_valuation"),
    ("additional",50,{},"AAPL","incomplete_valuation"),
    ("additional",50,{"NVDA":2},"BTC","candidate_quote_unavailable"),
    ("additional",50,{"NVDA":2},"SECRET_MISSING","unknown_or_inactive_listing"),
])
def test_browser_simulation_and_chat_use_same_scope(ask, monkeypatch, funding, amount, positions, asset, expected):
    async def blocked(*args):
        pytest.fail("private ledger accessed for browser simulation")
    monkeypatch.setattr(live,"dashboard",blocked)
    async def inspect(req, facts, tool, assets):
        return dict(facts=facts, result=await tool("investment_simulation", []))
    monkeypatch.setattr(live.portfolio_chat,"answer",inspect)
    c=TestClient(main.app,client=("browser-snapshot-tests",50000),headers={"Authorization":"Bearer "+"test-only"*6})
    payload={"visible_positions":positions,"simulation":{"asset_id":asset,"amount_usd":amount,"funding":funding}}
    r=c.post("/live/dashboard-simulation",json=payload)
    assert r.status_code==200
    report=r.json()
    chat=ask(**payload).json()
    assert report==chat["result"]
    assert report["basis"]=="browser_weights"
    assert chat["facts"]["symulacja"]["funding"]==funding
    if isinstance(expected,dict):
        assert report["status"]=="success"
        assert report["proposed"]==pytest.approx(expected)
        assert report["after"]["metrics"]["weights"]==pytest.approx(expected)
    else:
        assert report["reason"]==expected
        assert "proposed" not in report


def test_simulation_has_deterministic_offline_answer():
    facts={"symulacja":dict(asset_id="AAPL",amount_usd=50,funding="additional",status="success",
        as_of="2026-01-05",observations=120, before={"volatility":.2,"capital_hhi":1},
        after={"volatility":.15,"capital_hhi":.68},sources={"AAPL":{"source":"fixture"}})}
    result=live.portfolio_chat.safe_summary(facts,"Brak modelu.")
    assert "20.00% → 15.00%" in result["answer"]
    assert "1.0000 → 0.6800" in result["answer"]
    assert "fixture" in result["answer"] and result["sources"]["symulacja"]==facts["symulacja"]
    facts["symulacja"].update(status="requires_parameters", reason="cash_usd_unverified")
    result=live.portfolio_chat.safe_summary(facts,"Brak modelu.")
    assert "Brak potwierdzonego salda gotówki w USD" in result["answer"]
    assert "20.00%" not in result["answer"]

def test_browser_optimizer_and_future_on_actual_history(ask,monkeypatch):
    from datetime import UTC, datetime, timedelta
    import math
    async def blocked(*args):
        pytest.fail("private ledger accessed")
    monkeypatch.setattr(live,"dashboard",blocked)
    monkeypatch.setattr(live.live_features,"analyze",REAL_ANALYZE)
    today=datetime.now(UTC).date()
    async def history(source,symbol,day):
        gain=1 if symbol=="NVDA.US" else .25
        bars={str(today-timedelta(days=120-i)): {"price":100*(1+.0005*i+gain*.02*math.sin(i/3))}
              for i in range(120)}
        return {"source":source,"symbol":symbol,"retrieved":str(today),"bars":bars},False
    monkeypatch.setattr(live.live_features,"history",history)
    c=TestClient(main.app,client=("browser-snapshot-tests",50000),headers={"Authorization":"Bearer "+"test-only"*6})
    payload={"visible_positions":{"NVDA":2,"AAPL":1}}
    opt=c.post("/live/dashboard-optimization",json=payload).json()
    assert opt["status"]=="success",opt
    assert opt["basis"]=="browser_weights" and opt["weights"]=={"NVDA":.8,"AAPL":.2}
    assert sum(opt["target"].values())==pytest.approx(1)
    assert opt["metrics"]["volatility"]>=opt["after"]["metrics"]["volatility"]
    assert opt["observations"]==119
    result=c.post("/live/dashboard-future",json=payload).json()
    assert result["status"]=="success",result
    assert result["basis"]=="browser_weights" and result["initial_usd"]==250
    assert result["paths"]==500 and result["history"][-1]["month"]==3
    assert len(result["history"][-1]["real"])==2 and all(len(row)==3 and row==sorted(row) for row in result["history"][-1]["real"])
    for route in ("optimization","future"):
        for positions in ({},{"NVDA":1,"BTC":1}):
            assert c.post("/live/dashboard-"+route,json={"visible_positions":positions}).json()["status"]=="insufficient_evidence"
        async def stale(source,symbol,day):
            record,_=await history(source,symbol,day)
            return record,True
        monkeypatch.setattr(live.live_features,"history",stale)
        assert c.post("/live/dashboard-"+route,json=payload).json()["status"]=="stale"
        monkeypatch.setattr(live.live_features,"history",history)
