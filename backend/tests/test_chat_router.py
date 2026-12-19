from typing import get_args

import pytest

from chat_router import TOOL_REGISTRY, resolve_assets, route
from portfolio_chat import ToolRequest

ASSETS = ["NVDA", "BTC", "AAPL"]
FACTS = {"wagi": {"NVDA": 0.6, "AAPL": 0.4}}


@pytest.mark.parametrize("query,tool", [
    ("Cena Apple?", "quotes"), ("Historia NVDA", "history"),
    ("Wyniki finansowe Apple", "fundamentals"), ("Korelacje portfela", "portfolio_risk"),
    ("Inflacja", "macro"), ("Wiadomości", "news"), ("Teza NVDA", "asset_intelligence"),
    ("Konkurencja Apple", "relationships"), ("Beta portfela", "benchmark"),
    ("Ekspozycja sektorowa", "lookthrough"), ("Badania NVDA", "research"),
    ("Event impact", "event_research"), ("Optimize portfolio", "optimization"),
    ("Scenariusz portfela", "future"), ("Stress BTC", "stress"),
    ("Backtest Apple", "research_validation"), ("Simulate purchase", "investment_simulation"),
])
def test_route_contract(query, tool):
    result = route(query, [], ASSETS, FACTS)
    assert tool in {c["tool"] for c in result["calls"]}
    assert set(TOOL_REGISTRY) == set(get_args(ToolRequest.model_fields["tool"].annotation))
    for call in result["calls"]:
        ToolRequest.model_validate(call)
        assert set(call["assets"]) <= set(ASSETS)


def test_selective_planning_and_context():
    assert not route("Co to jest beta?", [], ASSETS, FACTS)["calls"]
    assert resolve_assets("A jej fundamenty?", ["Analiza NVIDII"], ASSETS) == ["NVDA"]
    assert route("Price of Bitcoin", [], ASSETS, FACTS)["calls"] == [
        dict(tool="quotes", assets=["BTC"])]
    assert route("A Apple?", ["Historia NVDA"], ASSETS, FACTS)["calls"] == [
        dict(tool="history", assets=["AAPL"])]
    result = route("Porównaj Apple i NVIDIĘ, wyniki finansowe i wycenę", [], ASSETS, FACTS)
    assert {"earnings", "comparison", "valuation"} <= set(result["intents"])
    assert all(c["assets"] == ["AAPL", "NVDA"] for c in result["calls"])


def test_call_budget():
    assets = [f"ABC{i}" for i in range(50)]
    plan = route("Analiza " + " ".join(assets), [], assets, {})
    assert len(plan["calls"]) == 12
    assert all(len(call["assets"]) == 5 for call in plan["calls"])


def test_resolve_explicit_registry_identity_without_ticker_collision():
    available = ["NVDA", "MSFT", "SEC:789019:Nasdaq:MSFT", "CG:bitcoin", "BTC"]
    assert resolve_assets("Wybrane aktywo SEC:789019:Nasdaq:MSFT. Oceń fundamenty.", [], available) == ["SEC:789019:Nasdaq:MSFT"]
    assert resolve_assets("Ocena CG:bitcoin.", [], available) == ["CG:bitcoin"]
    assert resolve_assets("Ocena UNKNOWN:MSFT.", [], available) == []


@pytest.mark.parametrize("query,tool",[
    ("Walidacja ryzyka portfela VaR","risk_model_validation"),
    ("Backtest optymalizacji portfela","allocation_validation"),
    ("Kalibracja Monte Carlo portfela","monte_carlo_validation"),
])
def test_quantitative_validation_planning(query,tool):
    result=route(query,[],ASSETS,FACTS)
    assert result["calls"][0]==dict(tool=tool,assets=[])
    ToolRequest.model_validate(result["calls"][0])
    assert tool in TOOL_REGISTRY
