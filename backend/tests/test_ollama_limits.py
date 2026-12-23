import asyncio
import json

import httpx
import pytest
import providers as p


@pytest.fixture
def run(monkeypatch):
    client = httpx.AsyncClient
    monkeypatch.setenv("CLARITY_AI_THINK", "1")
    monkeypatch.setenv("OLLAMA_URL", "http://localhost:11434")
    calls = []

    def execute(rows, schema=None, facts="sensitive"):
        async def handler(request):
            calls.append(json.loads(request.content))
            body = rows.pop(0)
            if isinstance(body, Exception):
                raise body
            if body == "memory":
                return httpx.Response(500, text="out of memory")
            return httpx.Response(200, json=body)

        monkeypatch.setattr(p.httpx, "AsyncClient", lambda **kw: client(
            transport=httpx.MockTransport(handler), **kw))

        async def ask():
            p.ollama_trace.set(())
            try:
                return await p.local_completion("qwen3:8b", "answer", {"facts":facts}, schema)
            finally:
                execute.trace = p.ollama_trace.get()
        return asyncio.run(ask())

    execute.calls = calls
    return execute


def row(text, reason="stop"):
    return {"message":{"content":text}, "done_reason":reason,
            "eval_count":10, "eval_duration":1_000_000_000}


def test_truncated_text_is_partial(run):
    result = run([row("Pełne zdanie. Niepełne 3.14", "length"), row("", "length")])
    assert "częściowa" in result and "Niepełne" not in result
    assert [x["status"] for x in run.trace] == ["retry", "partial"]
    assert run.trace[0]["tokens_per_second"] == 10
    assert "sensitive" not in str(run.trace)


def test_one_resynthesis_without_thinking(run):
    assert run([row("", "length"), row("Done.")]) == "Done."
    assert [r["think"] for r in run.calls] == [True, False]
    assert [x["status"] for x in run.trace] == ["retry", "complete"]


def test_bad_structure(run):
    with pytest.raises(p.IntegrationUnavailable):
        run([row("{"), row('{"calls":[]}', "length")], {"properties":{"calls":{}}})
    assert len(run.calls) == 2 and run.trace[-1]["profile"] == "plan"


def test_oversized(run):
    with pytest.raises(p.IntegrationUnavailable):
        run([], facts="x"*30000)
    assert not run.calls


@pytest.mark.parametrize("failure", ["memory", httpx.ReadTimeout("secret")])
def test_failure_no_retry(run, failure):
    with pytest.raises(p.IntegrationUnavailable):
        run([failure])
    assert len(run.calls) == 1 and "secret" not in str(run.trace)


def test_cancellation(run):
    with pytest.raises(asyncio.CancelledError):
        run_cancel(run)
    assert run.trace[-1]["status"] == "cancelled"


def run_cancel(run):
    async def cancel(*args, **kwargs):
        raise asyncio.CancelledError()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(httpx.AsyncClient, "post", cancel)
        run([])


def test_truncated_text_is_recovered_before_partial(run):
    assert run([row("Wstęp. Urwany fragment", "length"), row("Pełna analiza wraz z ograniczeniami.")]) == "Pełna analiza wraz z ograniczeniami."
    assert [r["status"] for r in run.trace] == ["retry", "complete"]
    assert run.calls[0]["messages"][1] == run.calls[1]["messages"][1]
    assert "trzech" not in run.calls[1]["messages"][0]["content"]


def test_actual_token_overrun_is_not_complete(run):
    bad = dict(row("Pełne zdanie."), prompt_eval_count=8100)
    result=run([bad, bad])
    assert "częściowa" in result and run.trace[-1]["stop"]=="context_overrun"
    assert run.trace[-1]["status"]=="partial"
    assert len(run.calls)==1
    assert run.trace[-1]["request_started"] is False


def test_retry_recalculates_observed_prompt_budget(run):
    first=dict(row("Wstęp.","length"),prompt_eval_count=6500)
    assert run([first,row("Zakończona analiza.")])=="Zakończona analiza."
    assert len(run.calls)==2
    second=run.calls[1]["options"]
    assert second["num_predict"]<run.calls[0]["options"]["num_predict"]
    assert run.trace[-1]["prompt_estimate"]+second["num_predict"]+p.context_builder.SAFETY<=second["num_ctx"]

