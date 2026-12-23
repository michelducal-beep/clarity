import asyncio
import json
from types import SimpleNamespace

import pytest

from news_chat import validate
from chat_router import route
from portfolio_chat import future_answer, margin_trend_defects, peer_answer, peer_fundamental_context, risk_availability_defects, valuation_defects


def test_news_selection_cannot_add_claims_or_reference_unretrieved_evidence():
    packets = [{"passages": ["Verified excerpt."], "mechanisms": {"policy_decision": "Conditional mechanism."}}]
    valid = dict(event=0, passage=0, mechanism="policy_decision")
    assert validate(json.dumps({"events": [valid]}), packets, 1)[0].passage == 0
    for changed in (dict(event=1), dict(passage=1), dict(mechanism="market_access"), dict(statement="Invented fact")):
        with pytest.raises(ValueError):
            validate(json.dumps({"events": [dict(valid, **changed)]}), packets, 1)


def test_unverified_cheap_expensive_and_industry_benchmark_claims_are_detected():
    assert valuation_defects("NVIDIA nie jest obecnie tania, ponieważ P/E przekracza średnią dla sektora.")
    assert valuation_defects("Obie spółki są atrakcyjne w kontekście wyceny.")
    assert not valuation_defects("Bez porównywalnego mnożnika wycena pozostaje nierozstrzygnięta.")


def test_seven_day_market_brief_requests_only_public_news():
    plan = route("Jakie wydarzenia gospodarcze miały największe znaczenie dla rynku w ostatnich siedmiu dniach?", [], [], {})
    assert plan["mode"] == "CURRENT_MARKET_ANALYSIS"
    assert plan["calls"] == [{"tool": "news", "assets": []}]


def test_comparison_resolves_an_unambiguous_sec_listing_by_ticker():
    registry = {"NVDA": {"ticker": "NVDA", "kind": "equity"},
                "SEC:2488:XNAS:AMD": {"ticker": "AMD", "kind": "equity"}}
    plan = route("Porównaj fundamentalnie NVIDIA i AMD.", [], registry, {})
    assert plan["resolved_assets"] == ["NVDA", "SEC:2488:XNAS:AMD"]


def test_peer_receipt_renders_only_matched_metrics_and_exact_reporting_period():
    sources = {"tool_fundamentals_1": {
        "SEC:2488:Nasdaq:AMD": {"registry": {"ticker": "AMD"}},
        "peer_comparison": {"common_metrics": ["operating_margin"], "rows": [
            {"asset_id": "SEC:2488:Nasdaq:AMD", "period_end": "2025-12-27",
             "metrics": {"operating_margin": {"value": .1}, "revenue_yoy": {"value": .3}}}
        ]},
    }}
    receipt = peer_fundamental_context(sources)
    assert "AMD · koniec okresu 2025-12-27 · marża operacyjna 10.00%" in receipt
    assert "30.00%" not in receipt


def test_peer_answer_retries_metric_selection_without_rendering_model_prose(monkeypatch):
    import providers

    rows = [{"asset_id":"NVDA", "period_end":"2026-01-25", "metrics":{"operating_margin":{"value":.6}}},
            {"asset_id":"AMD", "period_end":"2025-12-27", "metrics":{"operating_margin":{"value":.1}}}]
    facts = {"tool_fundamentals_1":{"peer_comparison":{"common_metrics":["operating_margin"],"rows":rows}}}
    replies = iter(['{"metrics":["invented_metric"]}', '{"metrics":["operating_margin"]}'])

    async def completion(*args):
        return next(replies)

    monkeypatch.setenv("OLLAMA_MODEL", "fixture")
    monkeypatch.setattr(providers, "local_completion", completion)
    trace = {"validation": []}
    result = asyncio.run(peer_answer(SimpleNamespace(question="Compare NVDA and AMD"), facts, trace))
    assert trace["validation"] == ["peer_selection_rejected", "peer_periods_and_metrics_validated"]
    assert "60.00%" in result["answer"] and "10.00%" in result["answer"]
    assert "invented_metric" not in result["answer"]


def test_empty_fomc_window_stays_empty_when_model_selects_policy_as_a_channel(monkeypatch):
    import providers

    async def completion(*args):
        return '{"channels":["policy"]}'

    monkeypatch.setenv("OLLAMA_MODEL", "fixture")
    monkeypatch.setattr(providers, "local_completion", completion)
    facts = {"tool_calendar_0":{"source":"BLS", "status":"partial", "bls_status":"unavailable",
                                "fomc":{"source":"Fed FOMC", "status":"success", "tentative_items":[], "days":7}}}
    trace = {"validation": []}
    result = asyncio.run(future_answer(SimpleNamespace(question="Next week?"), facts, trace))
    assert "nie ma posiedzeń w ciągu najbliższych 7 dni" in result["answer"]
    assert "BLS jest obecnie niedostępny" in result["answer"]
    assert "Jeżeli komunikat banku centralnego" in result["answer"]


def test_correlation_availability_comes_from_the_delivered_pairs():
    answer = "Brak danych o korelacji między spółkami."
    assert risk_availability_defects(answer, {"tool_portfolio_risk_0":{"strongest_pairs":[{"pair":["NVDA","AAPL"],"correlation":.1}]}})
    assert not risk_availability_defects(answer, {"tool_portfolio_risk_0":{}})


def test_company_margin_trend_requires_matched_direction():
    evidence = {"tool_fundamentals_1":{"NVDA":{"asset_id":"NVDA", "annual_comparison":{
        "changes":{"operating_margin":{"before":.62,"after":.60}}}}}}
    assert margin_trend_defects("Wzrost sprzedaży i rosnące marże poprawiły perspektywy.", evidence)
    assert not margin_trend_defects("Marża operacyjna spadła.", evidence)
    assert not margin_trend_defects("Jeśli marża operacyjna wzrośnie, zyski mogą wzrosnąć.", evidence)
