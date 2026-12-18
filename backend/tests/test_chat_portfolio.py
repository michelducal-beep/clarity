"""Private API through the actual context/tool bridge, with no external services."""
from fastapi.testclient import TestClient
import pytest
import live
import main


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

    async def risk(weights, assets):
        return {"status": "success", "assets": sorted(weights), "metrics": {"weights": weights}}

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
    client = TestClient(main.app, headers={"Authorization": "Bearer " + token})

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

def test_followup_resolves_prior_asset_but_explicit_question_wins(ask):
    prior = ["Co sądzisz o NVIDII?"]
    result = ask(question="A jej perspektywy?", previous=prior, visible_positions={}).json()
    assert result["allowed"] == ["NVDA"]
    assert set(result["sources"]["notowania"]) == {"NVDA"}
    other = ask(question="A co z Apple?", previous=prior, visible_positions={}).json()
    assert other["allowed"] == ["AAPL"]
