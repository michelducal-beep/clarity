"""Reported case regressions. Real code paths, controlled evidence/transport only."""
from datetime import datetime, timedelta, timezone
import asyncio
import pytest
import chat_router as router
import live_context as lc
import news_events as ne
import portfolio_chat as chat

TITLE="Christine Lagarde, Boris Vujčić: Monetary policy statement"
QUESTIONS=["Omów wiadomość: "+TITLE,"czy warto kupic aktualnie nvidie","ale ogolnie czy teraz jest dobra okazja do zakupu nvidia bo jest tanio"]

@pytest.mark.parametrize("weights",[{},{"AAPL":1},{"NVDA":.4,"AAPL":.35,"BTC":.25}])
def test_reported_conversation_modes(weights):
    prior=[]
    for q,mode in zip(QUESTIONS,["EVENT_ANALYSIS","ASSET_INVESTMENT_ANALYSIS","ASSET_INVESTMENT_ANALYSIS"]):
        plan=router.route(q,prior,["NVDA","AAPL","BTC"],{"wagi":weights})
        assert plan["mode"]==mode
        tools={c["tool"] for c in plan["calls"]}
        assert not tools.intersection(router._BOOK|{"investment_simulation"})
        if mode=="ASSET_INVESTMENT_ANALYSIS":
            assert {"quotes","fundamentals","history","asset_intelligence","news","macro"}<=tools
            assert plan["resolved_assets"]==["NVDA"]
        prior.append(q)

@pytest.mark.parametrize("q,mode",[
    ("Czy Nvidia jest tania?","ASSET_INVESTMENT_ANALYSIS"),
    ("Czy obecnie jest dobra okazja do zakupu NVDA?","ASSET_INVESTMENT_ANALYSIS"),
    ("Co się teraz dzieje na rynku?","CURRENT_MARKET_ANALYSIS"),
    ("Jak stopy procentowe wpływają na technologię?","GENERAL_ECONOMICS"),
    ("Omów najnowszą decyzję ECB","EVENT_ANALYSIS"),
    ("Jak decyzja ECB wpłynie na mój portfel?","PORTFOLIO_ANALYSIS"),
    ("Zasymuluj zakup NVDA za 1000 USD","INVESTMENT_SIMULATION"),
    ("Tryb demonstracyjny; brak rzeczywistych pozycji portfela. Omów wiadomość: "+TITLE,"EVENT_ANALYSIS"),
])
def test_required_routes(q,mode):
    assert router.route(q,[],["NVDA"],{})["mode"]==mode

def test_invalid_portfolio_dependency_rejected():
    plan=router.route(QUESTIONS[1],[],["NVDA"],{})
    assert chat.scope_defects("Nie warto kupować NVDA bez rzeczywistego portfela.",plan)
    assert not chat.scope_defects("Nominalny kurs nie przesądza o atrakcyjności wyceny.",plan)
    assert not chat.scope_defects("Bez portfela można ocenić spółkę; nie można dopasować inwestycji do klienta.",plan)
    assert chat.scope_defects("Brak rzeczywistych pozycji portfela uniemożliwia analizę wydarzenia.",{"mode":"EVENT_ANALYSIS"})
    assert not chat.scope_defects("Brak pozycji portfela uniemożliwia obliczenie ekspozycji.",{"mode":"PORTFOLIO_ANALYSIS"})

@pytest.fixture
def archive(monkeypatch,tmp_path):
    monkeypatch.setenv("DATABASE_URL","")
    monkeypatch.setenv("CLARITY_DB",str(tmp_path/"v7.sqlite"))
    now=datetime.now(timezone.utc)
    def article(title,source="ECB",hours=3,url="https://www.ecb.europa.eu/press/example",**extra):
        return dict(title=title,source=source,published_at=(now-timedelta(hours=hours)).isoformat(),url=url,**extra)
    lc.archive_articles([article(TITLE),article(TITLE+" (with Q&A)",url="https://www.ecb.europa.eu/press/alternate"),
                         article("Financial literacy conference",url="https://www.ecb.europa.eu/conf"),
                         article("NVIDIA quarterly earnings",source="fixture",url="https://example.com/nvda"),
                         article("NVIDIA old report",source="fixture",hours=169,url="https://example.com/old")],True)
    return {"NVDA":{"ticker":"NVDA","name":"NVIDIA","mic":"XNAS","kind":"equity"}}

def test_public_event_exact_and_personal_feed_no_filler(archive):
    public=lc.public_event_items(archive,question=QUESTIONS[0])
    assert len(public)==1 and public[0]["article_count"]==2
    assert len(public[0]["article_evidence"])==2 and ne.statement_title(public[0]["title"])==TITLE
    assert not lc.public_event_items(archive,question="Omów wiadomość: unrelated title")
    assert not lc.public_event_items(archive,question="Omów wydarzenie z banku centralnego.")
    assert lc.personalized_items({},archive,{})==[]
    for w in ({},{"NVDA":1}):
        rows=lc.personalized_items(w,archive,{"NVDA":10})
        assert [r["title"] for r in rows]==["NVIDIA quarterly earnings"]
        assert rows[0]["exposure"]==(1 if w else None)
        assert rows[0]["held_symbols"]==["NVDA"]
        assert rows[0]["impact_v2"]["affected_count"]==1

def test_missing_model_fallback_is_not_price_only(monkeypatch):
    async def unavailable(*args):
        raise chat.providers.IntegrationUnavailable("test")
    async def data(tool,assets):
        return {"status":"missing"}
    monkeypatch.setattr(chat.providers,"local_completion",unavailable)
    monkeypatch.setenv("OLLAMA_MODEL","mock")
    reply=asyncio.run(chat.answer(chat.Question(question=QUESTIONS[2],revision="r"),
        {"notowania":{"NVDA":{"price_usd":100,"source":"fixture","status":"success","observed_at":"2026-01-03"}}},
        data,["NVDA"]))
    assert reply["diagnostics"]["outcome"]=="fallback"
    assert "nie rozstrzygają" in reply["answer"] and "nie odpowiedź modelu" in reply["answer"]
    assert reply["status"]!="unverified_interpretation"


def test_exact_official_excerpt_parser_and_url_gate():
    assert ne.official_article_url("https://www.ecb.europa.eu//press/pressconf/date/2026/html/ecb.is261217.en.html")
    assert ne.official_article_url("https://www.ecb.europa.eu//press/press_conference/monetary-policy-statement/2026/html/ecb.is261217~6ec8abb070.en.html")
    for url in ("https://127.0.0.1/press/pressconf/date/2026/html/x.en.html","https://www.ecb.europa.eu.evil.test/press/pressconf/date/2026/html/x.en.html","https://www.ecb.europa.eu/other"):
        assert ne.official_article_url(url) is None
    content=b"<p>Navigation must not enter the article evidence at all, even if it is long enough.</p><main><p>Official synthetic test sentence describing a conditional monetary policy mechanism for parsing.</p></main>"
    assert ne.official_excerpt(content).startswith("Official synthetic test")
    assert "Navigation" not in ne.official_excerpt(content)


def test_annual_price_earnings_basis():
    import live_profiles
    profile={"method":"us_gaap_annual_usd_v2","status":"partial","source":"SEC fixture","observed_at":"2026-01-03","metrics":{"eps_diluted":{"value":5,"unit":"USD/shares","quality":"reported","filed":"2026-02-01"}}}
    quote={"status":"success","price_usd":100,"source":"quote fixture","observed_at":"2026-03-01T00:00:00+00:00"}
    result=live_profiles.price_to_reported_earnings(profile,quote)
    assert result["status"]=="conditional" and result["value"]==20
    assert "not TTM" in result["limitations"]
    assert live_profiles.price_to_reported_earnings(profile,dict(quote,status="stale"))["status"]=="insufficient_evidence"


@pytest.mark.parametrize("positions",[{},{"AAPL":2}])
def test_actual_browser_chat_bridge_reported_questions(archive, positions, monkeypatch):
    import live
    payloads=[]
    async def quotes(ids):
        assert ids=="NVDA", "Unexpected unrelated holdings quote"
        return {"quotes":{"NVDA":{"price_usd":100,"status":"success","source":"fixture","observed_at":"2026-03-01T00:00:00Z"}}}
    async def unavailable(*a,**k):
        raise chat.providers.IntegrationUnavailable("controlled")
    def no_macro(*a,**k):
        raise ValueError("controlled")
    async def model(model,prompt,payload,schema):
        assert not any(k in payload["facts"] for k in ("wagi","portfel","portfel_interfejsu","portfolio_quality"))
        payloads.append(payload)
        return "Dostępna informacja wymaga analizy ekonomicznej i rozważenia warunków alternatywnych."
    monkeypatch.setattr(live.market,"registry",lambda:archive)
    monkeypatch.setattr(live,"dashboard_quotes",quotes)
    monkeypatch.setattr(live.live_profiles,"profile",unavailable)
    monkeypatch.setattr(live.live_features,"history",unavailable)
    monkeypatch.setattr(live.regimes,"panel",no_macro)
    monkeypatch.setattr(chat.providers,"local_completion",model)
    monkeypatch.setenv("OLLAMA_MODEL","mock")
    async def conversation():
        previous=[]
        for q,mode in zip(QUESTIONS,["EVENT_ANALYSIS","ASSET_INVESTMENT_ANALYSIS","ASSET_INVESTMENT_ANALYSIS"]):
            result=await live.chat(live.AnalyticalQuestion(question=q,revision="browser",visible_positions=positions,previous=previous))
            assert result["diagnostics"]["mode"]==mode
            assert result["snapshot_id"] is None
            previous.append(q)
    asyncio.run(conversation())
    assert len(payloads)==3
    assert any("Monetary policy statement" in str(v) for v in payloads[0]["facts"].values())
    assert all(p["analytical_mode"]=="ASSET_INVESTMENT_ANALYSIS" for p in payloads[1:])

def test_targeted_news_provider_uses_only_bounded_public_tickers(monkeypatch):
    captured=[]
    async def fetch(url,params):
        captured.append((url,params))
        return {"data":[]}
    monkeypatch.setattr(chat.providers,"fetch",fetch)
    monkeypatch.setenv("MARKETAUX_API_KEY","fixture")
    asyncio.run(chat.providers.asset_news(["NVDA","AAPL"]))
    assert captured[0][1]["symbols"]=="AAPL,NVDA" and captured[0][1]["limit"]==10
    for invalid in (["http://example.test"],["NVDA",""],["NVDA"]*6):
        with pytest.raises(ValueError):
            asyncio.run(chat.providers.asset_news(invalid))
