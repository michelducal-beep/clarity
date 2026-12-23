import asyncio
import base64
import os
import secrets
from decimal import Decimal
import pytest
import store
import push
import spending
from fastapi import HTTPException


@pytest.fixture(autouse=True)
def config(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "db"))
    monkeypatch.setenv("CLARITY_VAPID_SUBJECT", "mailto:user@example.org")
    monkeypatch.setenv("CLARITY_VAPID_KEY", secrets.token_urlsafe(32))


def test_subscription(monkeypatch):
    for url in [
        "https://example.com/abc",
        "https://web.push.apple.com@localhost/a",
        "https://web.push.apple.com:443/a",
        "http://web.push.apple.com/abc",
    ]:
        with pytest.raises(HTTPException):
            push.validate(url)
    url = "https://web.push.apple.com/test-token"
    req = push.Subscription(endpoint=url)
    push.subscribe(req)
    assert "test-token" not in str(store.records("push:main"))
    calls = []

    async def send(client, endpoint, headers, content):
        assert not content and endpoint == url and not client.follow_redirects
        calls.append(headers["Authorization"])
        return push.httpx.Response(410)

    monkeypatch.setattr(push.httpx.AsyncClient, "post", send)
    asyncio.run(push.dispatch("main"))
    assert not store.records("push:main")
    token = calls[0].split("t=")[1].split(",")[0]
    message, sig = token.rsplit(".", 1)
    raw = base64.urlsafe_b64decode(sig + "==")
    push.credentials()[1].public_key().verify(
        push.utils.encode_dss_signature(
            int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big")
        ),
        message.encode(),
        push.ec.ECDSA(push.hashes.SHA256()),
    )
    assert os.environ["CLARITY_VAPID_KEY"] not in str(calls)


def test_persistent_reservation(monkeypatch):
    for key in ("INPUT_PER_MILLION", "OUTPUT_PER_MILLION"):
        monkeypatch.setenv("CLARITY_CLAUDE_USD_" + key, "1")
    monkeypatch.setenv("CLARITY_CLAUDE_USD_DAY", "0.1")
    ticket = spending.reserve()
    with pytest.raises(spending.BudgetExceeded):
        spending.reserve()
    spending.settle(ticket, dict(input_tokens=50, output_tokens=25))
    assert Decimal(spending.report()["month"]) == Decimal("0.000075")
    spending.reserve()
    monkeypatch.setenv("CLARITY_CLAUDE_USD_DAY", "NaN")
    with pytest.raises(spending.BudgetExceeded):
        spending.reserve()


def test_push_restarts_and_deduplicates(monkeypatch):
    req = push.Subscription(endpoint="https://web.push.apple.com/restart")
    push.subscribe(req)
    calls = []

    async def send(*args, **kwargs):
        calls.append(1)
        return push.httpx.Response(503 if len(calls) == 1 else 201)

    monkeypatch.setattr(push.httpx.AsyncClient, "post", send)
    asyncio.run(push.dispatch("main"))
    asyncio.run(push.dispatch("main", retry=True))
    assert len(calls) == 1
    row = store.get_record("push_status:main", req.uid())
    assert row["pending"]
    store.archive("push_status:main", {req.uid(): dict(row, due=0)})
    asyncio.run(push.dispatch("main", retry=True))
    asyncio.run(push.dispatch("main", retry=True))
    assert len(calls) == 2
    assert not store.get_record("push_status:main", req.uid())["pending"]
