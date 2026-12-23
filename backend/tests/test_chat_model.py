import asyncio
import json

import httpx
import pytest
from starlette.requests import Request

import chat_model
import live
import providers


def enabled(monkeypatch, *, budget=True):
    for key, value in {
        "CLARITY_CHAT_PROVIDER":"anthropic","CLARITY_CLOUD_AI_ENABLED":"1","ANTHROPIC_API_KEY":"test-only-credential",
        "ANTHROPIC_MODEL":"configured-claude","CLARITY_CLAUDE_USD_INPUT_PER_MILLION":"2",
        "CLARITY_CLAUDE_USD_OUTPUT_PER_MILLION":"10","CLARITY_CLAUDE_USD_DAY":"2",
        "CLARITY_CLAUDE_USD_MONTH":"2","CLARITY_CLAUDE_DAY_LIMIT":"12","CLARITY_CLAUDE_MONTH_LIMIT":"12",
    }.items():
        monkeypatch.setenv(key,value)
    if not budget:
        monkeypatch.delenv("CLARITY_CLAUDE_USD_DAY")


def test_missing_budget_stops_even_token_counting(monkeypatch):
    enabled(monkeypatch,budget=False)
    def forbidden(*args, **kwargs):
        pytest.fail("Cloud transport touched without a budget")
    monkeypatch.setattr(chat_model.httpx,"AsyncClient",forbidden)
    with chat_model.turn("anthropic"), pytest.raises(chat_model.Unavailable,match="explicit_budget_required"):
        asyncio.run(chat_model.complete("Analyze",{"question":"Public question"}))


def test_cloud_counts_and_meters_only_validated_model_request(monkeypatch):
    enabled(monkeypatch)
    paths=[]
    settlements=[]
    client=chat_model.httpx.AsyncClient
    def reply(request):
        paths.append(request.url.path)
        assert b"test-only-credential" not in request.content
        if request.url.path.endswith("/models/configured-claude"):
            return httpx.Response(200,json={"type":"model","id":"configured-claude"})
        if request.url.path.endswith("/count_tokens"):
            assert b"output_config" in request.content
            return httpx.Response(200,json={"input_tokens":800})
        return httpx.Response(200,json={"model":"configured-claude","stop_reason":"end_turn",
            "usage":{"input_tokens":800,"output_tokens":80},
            "content":[{"type":"thinking","thinking":"private"},{"type":"text","text":"{\"answer\":\"OK\"}"}]})
    monkeypatch.setattr(chat_model.httpx,"AsyncClient",lambda **kw:client(transport=httpx.MockTransport(reply),**kw))
    monkeypatch.setattr(chat_model.usage,"charge",lambda *a,**kw:"ticket")
    monkeypatch.setattr(chat_model.spending,"reserve",lambda:"hold")
    monkeypatch.setattr(chat_model.spending,"settle",lambda *a:settlements.append(a))

    async def evaluate():
        with chat_model.turn("anthropic"):
            raw=await chat_model.complete("Analyze",{"question":"Public data"},{
                "type":"object","properties":{"answer":{"type":"string","maxLength":80}},"required":["answer"],
            })
            assert raw=='{"answer":"OK"}'
            event=providers.ollama_trace.get()[-1]
            assert event["response_model"]=="configured-claude" and event["estimated_usd"]=="0.0024"
            assert event["api_invoked"] and event["fallback"] is False
            assert "private" not in str(event)
    asyncio.run(evaluate())
    assert paths==["/v1/models/configured-claude","/v1/messages/count_tokens","/v1/messages"]
    assert settlements==[("hold",{"input_tokens":800,"output_tokens":80})]


def test_structured_review_gets_enough_output_budget(monkeypatch):
    enabled(monkeypatch)
    bodies=[]
    client=chat_model.httpx.AsyncClient
    def reply(request):
        if request.url.path.endswith("/models/configured-claude"):
            return httpx.Response(200,json={"type":"model","id":"configured-claude"})
        if request.url.path.endswith("/count_tokens"):
            return httpx.Response(200,json={"input_tokens":900})
        bodies.append(json.loads(request.content))
        return httpx.Response(200,json={"model":"configured-claude","stop_reason":"end_turn",
            "usage":{"input_tokens":900,"output_tokens":120},
            "content":[{"type":"text","text":'{"issues":[],"corrected_answer":"Checked narrative."}'}]})
    monkeypatch.setattr(chat_model.httpx,"AsyncClient",lambda **kw:client(transport=httpx.MockTransport(reply),**kw))
    monkeypatch.setattr(chat_model.usage,"charge",lambda *a,**kw:"ticket")
    monkeypatch.setattr(chat_model.spending,"reserve",lambda:"hold")
    monkeypatch.setattr(chat_model.spending,"settle",lambda *a:None)
    schema={"type":"object","properties":{"issues":{"type":"array"},"corrected_answer":{"type":"string"}},
            "required":["issues","corrected_answer"]}
    async def evaluate():
        with chat_model.turn("anthropic"):
            return await chat_model.complete("Review",{"draft":"A short draft."},schema)
    assert asyncio.run(evaluate())=='{"issues":[],"corrected_answer":"Checked narrative."}'
    assert len(bodies)==1 and bodies[0]["max_tokens"]==4096


def test_http_cloud_scope_never_delivers_holdings_or_prior_thesis(monkeypatch):
    enabled(monkeypatch)
    scope={"type":"http","scheme":"http","server":("127.0.0.1",8000),"client":("127.0.0.1",8855),
           "path":"/live/chat","headers":[]}
    request=Request(scope)

    async def backend(question, _):
        assert chat_model.cloud()
        assert question.visible_positions=={} and question.prior_thesis is None
        return {"answer":"public","status":"unverified_interpretation"}

    monkeypatch.setattr(live,"_chat",backend)
    own=live.AnalyticalQuestion(question="Mam 3 akcje. Oceń mój portfel.",revision="browser")
    public=live.AnalyticalQuestion(question="Co oznacza spadek stóp dla NVDA?",revision="browser",
                                  visible_positions={"NVDA":123},prior_thesis="private thesis")
    assert asyncio.run(live.chat(own,http_request=request))["diagnostics"]["cloud_failure"]=="private_context"
    assert asyncio.run(live.chat(public,http_request=request))["answer"]=="public"
    scope["client"]=("192.0.2.1",8855)
    assert asyncio.run(live.chat(public,http_request=Request(scope)))["diagnostics"]["cloud_failure"]=="local_session_required"


def test_blocked_cloud_keeps_deterministic_evidence(monkeypatch):
    enabled(monkeypatch, budget=False)
    scope={"type":"http","scheme":"http","server":("127.0.0.1",8000),"client":("127.0.0.1",8855),
           "path":"/live/chat","headers":[]}
    async def backend(question, _):
        assert chat_model.cloud()
        assert chat_model.blocked()=="explicit_budget_required"
        assert question.visible_positions=={}
        return {"answer":"NVDA: 123 USD (fixture)", "sources":{"quote":{"price":123}},
                "status":"partial_data","diagnostics":{"outcome":"fallback"}}
    monkeypatch.setattr(live,"_chat",backend)
    result=asyncio.run(live.chat(live.AnalyticalQuestion(question="Co myślisz o NVDA?", revision="browser"),
                                 http_request=Request(scope)))
    assert result["status"]=="partial_data"
    assert "123 USD" in result["answer"]
    assert result["diagnostics"]["outcome"]=="deterministic_partial"
    assert result["diagnostics"]["fallback_provider"] is None
    assert "CLARITY_CLAUDE_USD_DAY" in result["diagnostics"]["configuration"]["missing_fields"]
    assert "test-only-credential" not in str(result)


def test_failed_model_preserves_sources(monkeypatch):
    enabled(monkeypatch)
    scope={"type":"http","scheme":"http","server":("127.0.0.1",8000),"client":("127.0.0.1",8855),
           "path":"/live/chat","headers":[]}
    async def backend(question, _):
        chat_model._TURN.get().failed="authentication_failed"
        return {"answer":"verified evidence", "sources":{"quote":{"price":123}},
                "status":"partial_data","diagnostics":{"outcome":"fallback"}}
    monkeypatch.setattr(live,"_chat",backend)
    result=asyncio.run(live.chat(live.AnalyticalQuestion(question="Co myślisz o NVDA?",revision="browser"),
                                 http_request=Request(scope)))
    assert "verified evidence" in result["answer"]
    assert "odrzucił uwierzytelnienie" in result["answer"]
