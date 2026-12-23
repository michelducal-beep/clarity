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


def test_relevant_low_grade_news_is_visible_pending(monkeypatch):
    import live_context
    row={"id":"real-linked","evidence":{"NVDA":{}}, "impact_v2":{
        "global_grade":0,"event_grade":1,"significance_score":None},
        "semantic":None,"analysis_status":"pending","importance":None}
    monkeypatch.setattr(live_context,"recent_items",lambda *a: [row])
    candidates=[]
    assert live_context.personalized_items({"NVDA":1},{"NVDA":{}},{"NVDA":1},
                                           candidates=candidates)==[]
    assert candidates[0]["id"]=="real-linked"
    assert candidates[0]["assessment_status"]=="insufficient_evidence"
    assert candidates[0]["importance"] is None


def test_blocked_cloud_runs_mandatory_tools_without_inference(monkeypatch):
    import asyncio
    import portfolio_chat
    import providers
    import live
    called=[]
    async def tools(name, assets, parameters=None):
        called.append(name)
        return {"status":"missing"}
    async def forbidden(*args, **kwargs):
        pytest.fail("No model call on blocked cloud configuration")
    monkeypatch.setattr(chat_model,"complete",forbidden)
    monkeypatch.setattr(providers,"local_completion",forbidden)
    async def run():
        with chat_model.turn("anthropic") as state:
            state.failed="explicit_budget_required"
            return await portfolio_chat.answer(live.AnalyticalQuestion(
                question="Czy warto kupić NVDA?", revision="browser"),
                {},tools,["NVDA"])
    result=asyncio.run(run())
    assert {"quotes","fundamentals","history","news"}<=set(called)
    assert result["diagnostics"]["outcome"]=="fallback"
