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
            assert {"quotes","fundamentals","history","news","calendar"}<=tools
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


def test_public_asset_history_scenario_and_transaction_routes():
    history = "Jak zmieniała się cena NVIDIA w ostatnich trzech latach?"
    plan = router.route(history, [], ["NVDA"], {})
    assert plan["calls"] == [{"tool": "history", "assets": ["NVDA"]}]
    assert router.asset_history_scope(history)[0] == 1095
    scenario = "Przeprowadź warunkową symulację tego aktywa na 12 miesięcy."
    plan = router.route(scenario, [history], ["NVDA"], {})
    assert plan["calls"] == [{"tool": "asset_scenario", "assets": ["NVDA"]}]
    assert router.scenario_months(scenario) == 12
    followup = router.route("A jeśli na 6 miesięcy?", ["Przeprowadź symulację NVIDIA na 12 miesięcy."], ["NVDA"], {})
    assert followup["calls"] == [{"tool": "asset_scenario", "assets": ["NVDA"]}]
    assert router.scenario_months("Symulacja na 96 mies.") is None


def test_public_scenario_narrative_rejects_forecast_and_reversed_majority():
    from portfolio_chat import scenario_defects, valuation_defects

    evidence = {"tool_asset_scenario_1": {"NVDA": {"status": "success", "sample_loss_share": .73}}}
    assert scenario_defects("Większość ścieżek przyniosła dodatni wynik.", evidence) == ["unsupported_scenario_direction"]
    assert scenario_defects("Istnieje wysokie prawdopodobieństwo spadku kursu.", evidence) == ["uncalibrated_event_probability"]
    assert not scenario_defects("Większość ścieżek zakończyła się stratą.", evidence)
    assert valuation_defects("Cena jest zgodna z jej wynikami.") == ["unsupported_valuation_comparison"]


def test_company_name_and_scope_safeguards():
    from portfolio_chat import asset_defects, historical_reaction_defects

    registry = {"SEC:18230:NYSE:CAT": {"ticker": "CAT", "name": "CATERPILLAR INC", "kind": "equity"}}
    plan = router.route("Przeanalizuj wyniki finansowe Caterpillar i jej rentowność.", [], registry, {})
    assert plan["resolved_assets"] == ["SEC:18230:NYSE:CAT"]
    assert any(call["tool"] == "fundamentals" for call in plan["calls"])
    evidence = {"tool_history_0": {"NVDA": {"windows": {"3y": {"status": "insufficient_evidence"}}}}}
    assert "unsupported_history_window" in asset_defects("W ostatnich trzech latach cena spadała.", evidence, scenario=False)
    assert not asset_defects("Brakuje danych z trzech lat, więc nie oceniam zmienności tego okresu.", evidence, scenario=False)
    evidence["tool_history_0"]["NVDA"]["windows"]["1y"] = {"status": "success", "return_fraction": -.228}
    assert "unsupported_price_direction" in asset_defects("Wzrost zysków odzwierciedlał się w zwyżce zwrotu rocznego.", evidence, scenario=False)
    assert "unsupported_decline_causality" in asset_defects("Spadek ceny nie wynika z pogorszenia fundamentów.", {}, scenario=False, decline=True)
    assert historical_reaction_defects("Wcześniejsze publikacje inflacji nie potwierdzają istotnego wpływu na sektor.", {}) == ["unsupported_historical_reaction"]


def test_unqualified_improvement_does_not_replace_a_reported_margin_decline():
    from portfolio_chat import margin_trend_defects

    evidence = {"tool_fundamentals_1": {"NVDA": {"asset_id": "NVDA", "annual_comparison": {
        "changes": {"operating_margin": {"before": .624, "after": .604}}
    }}}}
    assert margin_trend_defects("Aktualna rentowność NVIDIA wzrosła w porównaniu do rocznego okresu.", evidence) == [
        "unsupported_margin_trend"
    ]
    assert not margin_trend_defects("Marża operacyjna spadła, chociaż sprzedaż wzrosła.", evidence)


def test_investment_synthesis_keeps_hypotheses_separate_from_facts():
    from portfolio_chat import InvestmentConditions, explicit_valuation_defects

    conditions = InvestmentConditions(
        business="revenue_and_margin",
        valuation="earnings_at_fixed_price",
        downside="Jeśli ograniczenia sprzedaży się nasilą, spółka może stracić część potencjalnego popytu.",
    )
    assert "Znaczenie wyceny" in conditions.narrative()
    assert "wyższy zysk na akcję obniżyłby" in conditions.narrative()
    falsified = conditions.model_copy(update={"downside": "Spółka już utraciła dostęp do wszystkich rynków."})
    with pytest.raises(ValueError, match="unbound_investment_condition"):
        falsified.narrative()
    assert explicit_valuation_defects("Wzrost musi być niższy niż WACC.") == ["unsupported_explicit_valuation_claim"]
    assert not explicit_valuation_defects("Wzrost rezydualny musi być niższy niż stopa dyskontowa.")

def test_invalid_portfolio_dependency_rejected():
    plan=router.route(QUESTIONS[1],[],["NVDA"],{})
    assert chat.scope_defects("Nie warto kupować NVDA bez rzeczywistego portfela.",plan)
    assert chat.scope_defects("**Teza:** Warto kupić Nvidię aktualnie.",plan)==["unsupported_trade_conclusion"]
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
                         article("NVIDIA CEO attends personal event",source="fixture",url="https://example.com/personal"),
                         article("NVIDIA old report",source="fixture",hours=169,url="https://example.com/old")],True)
    return {"NVDA":{"ticker":"NVDA","name":"NVIDIA","mic":"XNAS","kind":"equity"}}

def test_public_event_exact_and_personal_feed_no_filler(archive):
    public=lc.public_event_items(archive,question=QUESTIONS[0])
    assert len(public)==1 and public[0]["article_count"]==2
    assert len(public[0]["article_evidence"])==2 and ne.statement_title(public[0]["title"])==TITLE
    assert not lc.public_event_items(archive,question="Omów wiadomość: unrelated title")
    assert not lc.public_event_items(archive,question="Omów wydarzenie z banku centralnego.")
    general=lc.personalized_items({},archive,{})
    assert [r["id"] for r in general]==[public[0]["id"]]
    assert general[0]["impact_v2"]["significance_score"]==75
    assert general[0]["impact_v2"]["portfolio_score"] is None
    scores=[]
    for w in ({},{"NVDA":.1},{"NVDA":1}):
        rows=lc.personalized_items(w,archive,{"NVDA":10})
        assert {r["id"] for r in rows if r["title"]!="NVIDIA quarterly earnings"}=={public[0]["id"]}
        issuer=next(r for r in rows if r["title"]=="NVIDIA quarterly earnings")
        assert issuer["exposure"]==w.get("NVDA")
        assert issuer["held_symbols"]==["NVDA"]
        assert issuer["impact_v2"]["affected_count"]==1
        assert issuer["impact_v2"]["significance_score"]==50
        assert "importance" not in issuer and issuer["assessment_status"]=="assessed"
        scores.append(issuer["impact_v2"]["portfolio_score"])
    assert scores==[None,5,50]


def test_formatting_does_not_create_numerical_claims():
    assert not chat.chat_guard.validate("1. Popyt może wesprzeć sprzedaż.\n2) Konkurencja może obniżyć marże.",{})
    assert "unsupported_number" in chat.chat_guard.validate("1. Popyt wzrósł o 10%.",{})
    result=chat.parse_answer('{"answer":"Wycena zależy od przyszłych przepływów.","sources":[]}',{})
    assert result.sources==[]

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
        assert not any(k in payload.get("facts", {}) for k in ("wagi","portfel","portfel_interfejsu","portfolio_quality"))
        payloads.append(payload)
        if "events" in payload:
            import json
            event = payload["events"][0]
            return json.dumps({"events": [{"event": 0, "passage": 0 if event["passages"] else None,
                                          "mechanism": next(iter(event["mechanisms"]), None)}]})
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
    assert "Monetary policy statement" in payloads[0]["events"][0]["title"]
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
