import asyncio
from types import SimpleNamespace

import investment_thesis as thesis


def test_synthesis_cannot_invent_risks_or_detach_periods(monkeypatch):
    profile=dict(asset_id="NVDA",source="SEC",observed_at="2026-01-25",registry={"ticker":"NVDA"},
                 metrics={
                     "revenue":dict(value=110e9,unit="USD",quality="reported"),
                     "net_income":dict(value=45e9,unit="USD",quality="reported"),
                 })
    facts={"tool_fundamentals_1":{"NVDA":profile}}
    plan=dict(resolved_assets=["NVDA"],mode="ASSET_INVESTMENT_ANALYSIS",intents=["thesis"])
    question=SimpleNamespace(question="Co myślisz o zakupie NVIDII teraz?")
    async def local(*args):
        return '{"strength":"reported_scale","risk":"powoduje 50% spadku","catalyst":null}'
    monkeypatch.setattr(thesis.providers,"local_completion",local)
    monkeypatch.setenv("OLLAMA_MODEL","mock")
    trace={"validation":[]}
    result=asyncio.run(thesis.answer(question,facts,plan,trace))
    assert trace["outcome"]=="fallback"
    assert "110,00 mld USD" in result["answer"] and "2026-01-25" in result["answer"]
    assert "50%" not in result["answer"] and "nierozstrzygnięta" in result["answer"]
