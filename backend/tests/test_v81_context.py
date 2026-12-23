import asyncio
import json
import pytest
import providers
import context_builder as cb
from inference_scheduler import InferenceScheduler


def test_one_compiler_preserves_question_method_and_receipts(monkeypatch):
    monkeypatch.setenv("CLARITY_AI_CONTEXT", "4096")
    payload={"question":"Czy NVDA jest tania?", "analytical_mode":"ASSET_INVESTMENT_ANALYSIS",
             "facts":{"tool_quotes_0":{"NVDA":{"price":123,"source":"test","as_of":"2026-01-01"}}},
             "library":{"notes":[{"source":"method/valuation","methodology":"Cena to nie wycena."}],"examples":["optional"*5000]},
             "evidence_receipts":[{"id":"test-id","unit":"USD","value":123}],"analytical_context":{"methodology":{"valuation":"Porównaj zyski i cenę."}}}
    packet=providers.prepare_context("system",payload)
    packed=json.loads(packet.text)
    assert packed["question"]==payload["question"]
    assert packed["facts"]==payload["facts"] and packed["evidence_receipts"]==payload["evidence_receipts"]
    assert packed["analytical_context"]==payload["analytical_context"]
    assert packed["library"]["notes"]==payload["library"]["notes"]
    assert packet.receipt["delivered_knowledge_ids"]==["method/valuation"]
    assert providers.prepare_context("system",packet) is packet
    assert payload["library"]["examples"]
    assert packet.estimate+768+cb.SAFETY<=4096


def test_never_drop_mandatory_context(monkeypatch):
    monkeypatch.setenv("CLARITY_AI_CONTEXT", "4096")
    with pytest.raises(providers.IntegrationUnavailable,match="mandatory context"):
        providers.prepare_context("system",{"question":"Exact", "facts":{"source":"x"*20000},"library":{"notes":[{"source":"essential"}]}})


def test_bulk_trim_reports_paths_but_retains_record():
    payload={"facts":{"record":{"dates":["2026-01-01"]*4000,"metric":5,"as_of":"2026-01-01","source":"S"}}}
    packet=providers.prepare_context("prompt",payload)
    assert packet["facts"]["record"]=={"metric":5,"as_of":"2026-01-01","source":"S"}
    assert packet.receipt["included_fact_keys"]==["record"]
    assert packet.receipt["omitted_components"]==["facts.record.dates"]


def test_scheduler_prioritizes_interactive_and_releases_cancelled():
    async def scenario():
        scheduler=InferenceScheduler(); order=[]
        async def worker(label,priority):
            async with scheduler.slot(priority):
                order.append(label)
        async with scheduler.slot():
            news=asyncio.create_task(worker("news",3))
            await asyncio.sleep(0)
            cancelled=asyncio.create_task(worker("cancelled",0))
            await asyncio.sleep(0)
            cancelled.cancel()
            with pytest.raises(asyncio.CancelledError): await cancelled
            chat=asyncio.create_task(worker("chat",0))
            await asyncio.sleep(0)
        await asyncio.gather(chat,news)
        assert order==["chat","news"]
        async with scheduler.slot(): pass
    asyncio.run(scenario())


def test_purchase_knowledge_is_not_allocation():
    import chat_library
    import economic_intelligence
    library=chat_library.retrieve("czy warto kupic aktualnie nvidie",["asset","valuation","thesis"],mode="ASSET_INVESTMENT_ANALYSIS")
    assert library["notes"][0]["source"].endswith("#valuation")
    assert not any(n["source"].endswith("#allocation") for n in library["notes"])
    cards=economic_intelligence.task_mechanisms("czy warto kupic aktualnie nvidie",{},"ASSET_INVESTMENT_ANALYSIS")
    assert any(r["id"]=="chip-supply" for r in cards)
    assert all(r["validation_status"]=="reference_unvalidated" for r in cards)
