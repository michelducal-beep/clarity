import base64
from datetime import datetime, timezone, timedelta
from io import BytesIO

import httpx
import openpyxl
import pytest
import numpy as np
from fastapi.testclient import TestClient
import main, knowledge, transport, providers


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "data.db"))
    monkeypatch.setenv("CLARITY_TOKEN", "T" * 40)
    return TestClient(main.app, headers={"Authorization": "Bearer " + "T" * 40})


def test_collision_and_basket(client):
    item = dict(
        id="USR:1",
        ticker="NVDA",
        name="Other",
        kind="custom",
        mic="ABCD",
        source="fixture",
        updated="2024-01-01T10:00:00Z",
    )
    assert client.post("/knowledge/registry", json=[item]).is_success
    assert (
        client.post("/knowledge/registry", json=[dict(item, id="USR:2")]).status_code
        == 409
    )
    assert client.get("/knowledge/registry?q=NVDA").json()["items"][0]["collision"]
    series = {
        (datetime.now(timezone.utc).date() - timedelta(days=i + 1)).isoformat(): 100 + i
        for i in range(65)
    }
    payload = dict(
        name="Fixture",
        source="synthetic",
        synthetic=True,
        adjusted=True,
        currency="PLN",
        series={"USR:1": series},
        weights={"USR:1": 1},
    )
    r = client.post("/knowledge/analyze", json=payload)
    assert r.is_success and r.json()["count"] == 64
    assert client.get("/knowledge/baskets").json()[0]["name"] == "Fixture"


def test_preview_files_and_coverage(client):
    def upload(fmt, data):
        return client.post(
            "/knowledge/preview",
            json={"format": fmt, "encoded": base64.b64encode(data).decode()},
        )

    wb = openpyxl.Workbook()
    wb.active.append(["id", "weight"])
    wb.active.append(["NVDA", 0.6])
    wb.active.append(["AAPL", 0.4])
    file = BytesIO()
    wb.save(file)
    for fmt, data in (
        ("csv", b"Ticker;weight\nNVDA;60%\nAAPL;40%"),
        ("json", b'{"NVDA":0.6,"AAPL":0.4}'),
        ("xlsx", file.getvalue()),
    ):
        result = upload(fmt, data)
        assert (
            result.is_success
            and result.json()["coverage"] == 1
            and not result.json()["verified"]
        )
    assert upload("csv", b"id,weight\nNVDA,0.2\nNVDA,0.2").status_code == 422
    assert upload("xlsx", b"invalid").status_code == 422
    proof = dict(
        fund="SPY",
        observed_at="2025-01-01T10:00:00Z",
        weights={"NVDA": 0.6},
        partial=True,
        verified=True,
        evidence="test data",
    )
    assert client.post("/holdings", json=proof).is_success
    body = dict(weights={"NVDA": 0.5, "SPY": 0.5})
    x = client.post("/knowledge/lookthrough", json=body).json()
    assert x["coverage"] == 0.8 and len(x["exposures"][0]["via"]) == 2
    assert (
        client.post(
            "/knowledge/lookthrough", json=dict(body, as_of="2024-01-01T00:00:00Z")
        ).json()["coverage"]
        == 0.5
    )


def test_dated_graph():
    now = datetime.now(timezone.utc)
    e = dict(
        source="A",
        target="B",
        verified=True,
        evidence="fixture",
        weight=0.8,
        observed_at=now.isoformat(),
        relationship="factor",
    )
    edges = [e, dict(e, source="B", target="C"), dict(e, source="C", target="A")]
    p = knowledge.propagate(["A"], edges, now)
    assert p["C"]["path"] == ["A", "B", "C"] and np.isclose(p["C"]["fraction"], 0.32)
    assert len(knowledge.propagate(["A"], edges, now + timedelta(days=731))) == 1
    assert not knowledge.snapshot([e, dict(e, weight=0.9)], now)[0]


def test_probe_privacy_and_cache(client, monkeypatch):
    transport.cache.clear()
    monkeypatch.setenv("COINGECKO_API_KEY", "fake-credential")
    original = httpx.AsyncClient
    calls = []

    def handler(req):
        calls.append(req.url.host)
        return httpx.Response(
            200, json={"bitcoin": {"usd": 10}}, headers={"X-RateLimit-Remaining": "100"}
        )

    monkeypatch.setattr(
        transport.httpx,
        "AsyncClient",
        lambda **kw: original(transport=httpx.MockTransport(handler), **kw),
    )
    for _ in range(2):
        r = client.post("/integrations/test/CoinGecko")
        assert "fake-credential" not in r.text and r.is_success
        assert next(row for row in r.json() if row["name"] == "CoinGecko")["validated"]
    assert len(calls) == 1
    monkeypatch.setenv("OLLAMA_URL", "https://invalid.example")
    with pytest.raises(transport.IntegrationUnavailable):
        providers.model_url()


def test_quotes_schema(client, monkeypatch):
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "fixture")
    monkeypatch.delenv("COINGECKO_API_KEY", raising=False)

    async def wrong(*a, **kw):
        return {"AAPL": {"price": "invalid"}}

    monkeypatch.setattr(providers, "fetch", wrong)
    assert client.get("/quotes").status_code == 503


def test_issuer_fixture(client):
    wb = openpyxl.Workbook()
    for row in [
        ["Fund", "Test"],
        ["Ticker", "SPY"],
        ["Holdings", "As of 10-Dec-2025"],
        [],
        ["Name", "Ticker", "Identifier", "SEDOL", "Weight"],
        ["Test", "AAPL", None, None, 98],
        ["US DOLLAR", "-", None, None, 1],
        ["Notice"],
    ]:
        wb.active.append(row)
    file = BytesIO()
    wb.save(file)
    result = knowledge.parse_spy(file.getvalue())
    assert result["coverage"] == 0.99 and result["weights"]["CASH:USD"] == 0.01
    assert result["verified"] is False


def test_reference_probes(client, monkeypatch):
    original = httpx.AsyncClient
    calls = []
    providers.cache.clear()

    def handler(req):
        calls.append(req.url.host)
        return httpx.Response(200, json=[{"data": [{"figi": "example"}]}])

    monkeypatch.setattr(
        httpx, "AsyncClient",
        lambda **kw: original(transport=httpx.MockTransport(handler), **kw),
    )
    for _ in range(2):
        data = client.post("/integrations/test/OpenFIGI").json()
        assert next(row for row in data if row["name"] == "OpenFIGI")["validated"]
    assert calls == ["api.openfigi.com"]
    providers.cache.clear()

    async def missing():
        raise ValueError()

    monkeypatch.setattr(knowledge, "spy", missing)
    data = client.post("/integrations/test/State%20Street").json()
    assert next(row for row in data if row["name"] == "State Street")["validated"] is False


def test_nested_funds_conserve_exposure_and_stop_cycles(client):
    proof = dict(verified=True, evidence="synthetic", observed_at="2025-01-01T00:00:00Z")
    for fund, weights in [("SPY", {"VWCE": .5, "NVDA": .5}),
                          ("VWCE", {"SPY": .2, "NVDA": .8})]:
        assert client.post("/holdings", json=dict(proof, fund=fund, weights=weights)).is_success
    result = client.post("/knowledge/lookthrough", json={"weights": {"SPY": .5, "VWCE": .25, "NVDA": .25}}).json()
    assert result["coverage"] == pytest.approx(.925)
    assert result["unresolved"]["cycle"] == pytest.approx(.075)
    assert result["matrix"][0][1] == pytest.approx(.9)
    assert len(result["exposures"][0]["via"]) == 3
    assert result["partial"]


def test_nested_missing_depth():
    funds = {str(i): {str(i+1): 1} for i in range(10)}
    result = knowledge.expand({"0": .6, "unknown": .4}, funds, set(funds) | {"unknown"})
    assert result["unresolved"] == {"depth": .6, "missing": .4}
    assert result["coverage"] == 0


def test_external_book_restoration_and_valuation(client):
    buy = dict(id="SEC:789019:Nasdaq:MSFT", kind="trade", quantity=2, price=10,
               currency="USD", fx=4, at="2025-02-01T00:00:00.000Z")
    mark = dict(buy, kind="mark", quantity=1, price=15)
    path = "/snapshots?book=External"
    for rows in [[mark], [buy, dict(mark, quantity=2)], [dict(buy, id="USR:missing")]]:
        assert client.post(path, json={"trades": rows}).status_code == 422
    rows = [buy, mark, dict(buy, quantity=-1)]
    assert client.post(path, json={"trades": rows}).is_success
    assert client.get(path).json()["trades"] == rows
