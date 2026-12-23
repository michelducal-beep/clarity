"""Regression cases for actual V5 gaps. Synthetic fixtures, not a financial corpus."""
import asyncio

import pytest

import chat_guard as guard
import chat_evidence as evidence
import chat_router as router
import portfolio_chat as chat


RISK = {"status":"success","snapshot_id":"snap","as_of":"2026-01-03","metrics":{"var_95":.04,"es":.05,"volatility":.12}}
QUOTE = {"quotes":{"NVDA":{"status":"success","price_usd":100,"observed_at":"2026-01-03","source":"fixture"},
                    "MSFT":{"status":"success","price_usd":200,"observed_at":"2026-01-03","source":"fixture"}}}
FACTS = {"tool_portfolio_risk_0":RISK,"tool_quotes_0":QUOTE,"wagi":{"NVDA":.4,"MSFT":.6}}


@pytest.mark.parametrize("claim",[
    "Marża wynosi 4%.","Cena wynosi 100 USD dla MSFT.","Cena MSFT wynosi 100 USD.",
    "VaR wynosi 4 pkt proc.","VaR w skali roku wynosi 4%.","ES wynosi 4%.",
    "Udział MSFT wynosi 40%.","Cena NVDA wynosi 100 USD na 2026-01-02.",
    "Ryzyko NVDA: VaR 4%.","Zmienność dzienna 12%.","Wzrośnie o 12%.",
    "Cena 100 USD.","VaR 4%, 4% marży.","Korelacja wynosi 0,4.","Oczekiwany zwrot wynosi 12%.",
])
def test_bad_claims(claim):
    assert guard.validate(claim,FACTS)


@pytest.mark.parametrize("claim",[
    "VaR dzienny wynosi 4%.","ES 5%.","Zmienność roczna wynosi 12%.",
    "Cena NVDA 100 USD.","Cena 200 USD dla MSFT.","NVDA 100 USD na 2026-01-03.",
    "Udział MSFT wynosi 60%.",
])
def test_good_claims(claim):
    assert not guard.validate(claim,FACTS)


@pytest.mark.parametrize("extra",[
    {"mode":"demo"},{"status":"stale"},{"quality":"synthetic"},{"status":"hypothetical"},
    {"stale":True},{"source":"demo"},{"status":"unverified_semantics"},
])
def test_non_observations(extra):
    assert guard.validate("Cena NVDA 100 USD.",{"notowania":{"NVDA":{"price_usd":100,**extra}}})


def test_manifest_and_presented_budget():
    rows=guard.manifest(FACTS)
    assert rows==guard.manifest(FACTS)
    assert len({r["id"] for r in rows})==len(rows)
    var=next(r for r in rows if r["metric"]=="var_95")
    assert (var["snapshot_id"],var["horizon"],var["unit"])==("snap","one_observation","fraction")
    assert not guard.validate("VaR 4%.",FACTS,presented=FACTS)
    assert guard.validate("VaR 4%.",FACTS,presented={"tool_portfolio_risk_0":{"metrics":{"var_95":.04}}})
    assert guard.validate("VaR 4%.",FACTS,presented={"tool_quotes_0":QUOTE})


@pytest.mark.parametrize("key",["portfolio_risk","optimization","future","benchmark","lookthrough","risk_model_validation","allocation_validation","monte_carlo_validation"])
@pytest.mark.parametrize("snapshot",[None,"other"])
def test_snapshot_identity(key,snapshot):
    assert evidence.checks({"portfel_interfejsu":{"snapshot_id":"snap"},f"tool_{key}_0":{"status":"success","snapshot_id":snapshot}})
    assert not evidence.checks({"portfel_interfejsu":{"snapshot_id":"snap"},f"tool_{key}_0":{"status":"success","snapshot_id":"snap"}})


@pytest.mark.parametrize("name,assets,reason",[
    ("quotes",["NVDA","NVDA"],"duplicate_assets"),
    ("fundamentals",["UNKNOWN"],"rejected_scope"),
    ("macro",["NVDA"],"invalid_cardinality"),
    ("history",[],"invalid_cardinality"),
    ("trade",[],"invalid_contract"),
    ("research",[] ,None),("quotes",["NVDA"],None),
])
def test_authorized_call(name,assets,reason):
    assert router.validate_call(name,assets,{"NVDA"})==reason


def test_no_purchase_from_mc_request():
    plan=router.route("Kalibracja symulacji Monte Carlo portfela",[],["NVDA"],{"wagi":{"NVDA":1}})
    assert "investment_simulation" not in [c["tool"] for c in plan["calls"]]
    assert plan["depth"]!="simple"
    assert router.resolve_assets("Jak wpłynie to na portfel?",["Wyniki Apple"],["AAPL"])==["AAPL"]


def test_dependency_failure_does_not_run_event_research(monkeypatch):
    calls=[]
    async def runner(tool,assets):
        calls.append(tool)
        return {"status":"missing"}
    async def model(*args):
        return "Brak danych pozwalających ocenić wpływ."
    monkeypatch.setattr(chat.providers,"local_completion",model)
    monkeypatch.setenv("OLLAMA_MODEL","mock")
    result=asyncio.run(chat.answer(chat.Question(question="Wpływ wydarzeń na portfel",revision="r"),
                      {"wagi":{"NVDA":1}},runner,["NVDA"]))
    assert "news" in calls and "event_research" not in calls
    assert any(r["status"]=="blocked_dependency" for r in result["diagnostics"]["tools"])


def test_period_matched_fundamental_signals():
    def row(end,start,values):
        return {"end":end,"available_at":str(int(end[:4])+1)+"-02-01T00:00:00Z",
            "metrics":{k:{"value":v,"unit":"USD","quality":"reported","tag":k,"start":start} for k,v in values.items()}}
    p={"status":"success","method":"us_gaap_annual_usd_v2","source":"fixture","asset_id":"A",
       "history":[row("2024-12-31","2024-01-01",{"revenue":100,"operating_income":20,"net_income":10,"operating_cash_flow":15}),
                  row("2025-12-31","2025-01-01",{"revenue":120,"operating_income":18,"net_income":12,"operating_cash_flow":10})]}
    result=evidence.fundamental_trends(p)
    assert set(result["signals"])=={"revenue_up_margin_down","earnings_up_operating_cash_down"}
    assert result["changes"]["operating_margin"]=={"before":.2,"after":.15,"unit":"fraction"}
    p["history"][1]["metrics"]["revenue"]["tag"]="different"
    assert "revenue_up_margin_down" not in evidence.fundamental_trends(p)["signals"]
    p["status"]="stale"
    assert not evidence.fundamental_trends(p)


def test_repair_once_and_revalidate(monkeypatch):
    calls=[]
    async def model(model,prompt,payload,schema):
        calls.append(schema)
        if schema:
            return '{"corrected_answer":"VaR dzienny wynosi 4%."}'
        return "Marża wynosi 4%."
    monkeypatch.setattr(chat.providers,"local_completion",model)
    monkeypatch.setenv("OLLAMA_MODEL","mock")
    reply=asyncio.run(chat.answer(chat.Question(question="Ryzyko",revision="r"),
                      {"tool_portfolio_risk_0":RISK}))
    assert len(calls)==2 and reply["diagnostics"]["repair"]["accepted"]
    assert "Marża" not in reply["answer"] and "VaR dzienny wynosi 4%" in reply["answer"]


def test_repair_cannot_introduce_new_number(monkeypatch):
    calls=[]
    async def model(model,prompt,payload,schema):
        calls.append(schema)
        if schema:
            return '{"corrected_answer":"VaR wynosi 999%."}'
        return "Marża wynosi 4%."
    monkeypatch.setattr(chat.providers,"local_completion",model)
    monkeypatch.setenv("OLLAMA_MODEL","mock")
    reply=asyncio.run(chat.answer(chat.Question(question="Ryzyko",revision="r"),
                      {"tool_portfolio_risk_0":RISK}))
    assert len(calls)==2 and not reply["diagnostics"]["repair"]["accepted"]
    assert "999%" not in reply["answer"] and "Marża" not in reply["answer"]


def test_rag_frozen_evaluation():
    import chat_rag_benchmark
    result=chat_rag_benchmark.evaluate()
    assert result["positive_queries"]==198 and result["negative_queries"]==2
    assert result["candidate"]["all"]["recall_at_5"]>result["baseline"]["all"]["recall_at_5"]
    assert result["candidate"]["holdout"]["recall_at_5"]>result["baseline"]["holdout"]["recall_at_5"]
    assert result["candidate"]["negative_abstentions"]==2
    # Threshold 95% is NOT asserted or altered: explicit release gate remains open.


def test_v5_tool_cases():
    import intelligence_acceptance
    result=intelligence_acceptance.controlled()["tool_routing"]
    assert result["total"]==50 and result["passed"]==50


def test_shared_sample_conflicts():
    facts={"tool_portfolio_risk_0":{"status":"success","sources":{"A":{"data_hash":"a"}}},
           "tool_optimization_1":{"status":"success","sources":{"A":{"data_hash":"b"}},"panel_receipt":"x"},
           "tool_future_2":{"status":"success","panel_receipt":"y"}}
    errors=evidence.checks(facts)
    assert len(errors)==2
    facts["tool_future_2"]["panel_receipt"]="x"
    facts["tool_optimization_1"]["sources"]["A"]["data_hash"]="a"
    assert not evidence.checks(facts)


def test_real_model_acceptance_reserve_counts_completed_synthesis_only(monkeypatch):
    import intelligence_acceptance as ia
    class Reply:
        def raise_for_status(self): pass
        def json(self): return {"models":[{"name":"qwen3:8b"}]}
    class Client:
        async def __aenter__(self): return self
        async def __aexit__(self,*args): pass
        async def get(self,*args): return Reply()
    async def simulate_acceptance_transport(question,*args):
        # Deliberately blocked case has no synthesis. Mock is confined to this
        # unit test and is never part of actual acceptance execution.
        complete=question.question!=ia.CASES[49][1]
        return {"answer":"fixture","status":"partial_data","diagnostics":{
            "synthesis":{"status":"complete","generated_tokens":3} if complete else {},
            "tools":[],"validation":[]}}
    monkeypatch.setenv("OLLAMA_MODEL","qwen3:8b")
    monkeypatch.setattr(ia.httpx,"AsyncClient",lambda **kwargs:Client())
    monkeypatch.setattr(ia.providers,"model_url",lambda:"http://127.0.0.1:11434")
    monkeypatch.setattr(ia.chat,"answer",simulate_acceptance_transport)
    result=asyncio.run(ia.model_examples())
    assert result["attempted"]==51 and result["evaluated"]==50
    assert len({c["question"] for c in result["cases"]})==51
    assert result["status"]=="requires_independent_review"


def test_frozen_hash_portable_crlf_not_label_changes():
    from pathlib import Path
    from chat_rag_benchmark import verified_corpus
    raw=(Path(__file__).parents[1]/"chat_rag_cases.json").read_bytes().replace(b"\r\n",b"\n")
    assert verified_corpus(raw)==verified_corpus(raw.replace(b"\n",b"\r\n"))
    with pytest.raises(ValueError,match="Frozen retrieval labels changed"):
        verified_corpus(raw.replace(b'"micro"',b'"other"',1))
