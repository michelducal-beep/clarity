"""Recovery controls; no real keys, provider calls or private data."""
import pytest
import chat_router
import newsroom
import chat_model


@pytest.mark.parametrize("question", [
    "CO MYSLISZ O ZAKUPIE NVDI",
    "Co myślisz o zakupie NVDA?",
    "czy warto kupic nvidie",
])
def test_nvda_plan(question):
    plan = chat_router.route(question, [], ["NVDA", "AAPL"], {})
    assert plan["resolved_assets"] == ["NVDA"]
    assert plan["mode"] == "ASSET_INVESTMENT_ANALYSIS"
    assert {"quotes", "fundamentals", "history", "news"} <= {c["tool"] for c in plan["calls"]}


def test_exact_ticker_precedes_alias():
    assert chat_router.resolve_assets("Kup NVDI", [], ["NVDA", "NVDI"]) == ["NVDI"]
    assert chat_router.resolve_assets("Kup UNKNOWN", [], ["NVDA"]) == []


@pytest.mark.parametrize("setting,minutes", [(None,30),("0",0),("15",15),("bad",0),("5",0)])
def test_news_schedule(monkeypatch,setting,minutes):
    if setting is None:
        monkeypatch.delenv("NEWS_INTERVAL_MINUTES", raising=False)
    else:
        monkeypatch.setenv("NEWS_INTERVAL_MINUTES", setting)
    monkeypatch.setenv("OLLAMA_MODEL", "qwen-test")
    monkeypatch.setenv("CLARITY_CHAT_PROVIDER", "anthropic")
    assert newsroom.polling_status() == {
        "polling_enabled": bool(minutes), "interval_minutes": minutes, "local_model_configured": True
    }
    assert chat_model.configured() == "anthropic"
    assert not chat_model.cloud()  # background task is not an interactive chat turn
