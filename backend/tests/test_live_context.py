import asyncio
from datetime import datetime, timezone, timedelta
import pytest

import live_context as lc
import store

run = asyncio.run


@pytest.fixture
def feed(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "test.sqlite3"))
    lc.intelligence.attempts.clear()
    lc.intelligence.cache.clear()
    publication = datetime.now(timezone.utc) - timedelta(days=2)
    article = dict(
        title="NVIDIA earnings update",
        published_at=publication.isoformat(),
        source="wire",
        entities=[{"symbol": "NVDA", "exchange": "NASDAQ"}],
    )

    async def news():
        return dict(
            data=[article, article, dict(article, published_at="2099-01-01T00:00:00Z")]
        )

    monkeypatch.setattr(lc.providers, "news", news)
    registry = {
        "NVDA": {"ticker": "NVDA", "mic": "XNAS", "name": "NVIDIA"},
        "AAPL": {"ticker": "AAPL", "mic": "XNAS", "name": "Apple"},
        "USR:NVDA": {"ticker": "NVDA", "mic": "XXXX", "name": "other"},
    }
    return article, registry, {"NVDA": 0.4, "AAPL": 0.5, "USR:NVDA": 0.1}


def test_identity_exposure_and_fallback(feed, monkeypatch):
    article, registry, weights = feed
    pub = datetime.fromisoformat(article["published_at"])
    edge = dict(
        source="NVDA",
        target="AAPL",
        relationship="vendor",
        verified=True,
        observed_at=(pub - timedelta(days=1)).isoformat(),
        evidence="contract",
        weight=0.4,
    )
    store.archive(
        "edges",
        {
            "a": edge,
            "b": dict(
                edge,
                target="USR:NVDA",
                observed_at=(pub + timedelta(days=1)).isoformat(),
            ),
        },
    )
    result = run(lc.headlines(weights, registry))
    assert len(result["items"]) == 1
    row = result["items"][0]
    assert row["exposure"] == 0.9 and row["direct"] == 0.4
    assert row["importance"] == pytest.approx(0.5)
    assert row["direction"] is None and len(row["scenarios"]) == 2
    assert "exposure" not in store.get_record(lc.ARCHIVE, row["id"])

    async def down():
        raise lc.providers.IntegrationUnavailable("secret")

    monkeypatch.setattr(lc.providers, "news", down)
    result = run(lc.headlines({"AAPL": 1}, registry))
    assert result["status"] == "stale_data" and result["items"][0]["exposure"] == 1


def test_ambiguous_ticker(feed):
    article, registry, weights = feed
    article.update(title="NVDA earnings update", entities=[])
    assert run(lc.headlines(weights, registry))["items"][0]["symbols"] == []


def test_context_no_automatic_ai_or_account_leak(feed, monkeypatch):
    _, registry, weights = feed
    uid = run(lc.headlines(weights, registry))["items"][0]["id"]
    requests = []

    async def cloud(payload):
        requests.append(payload)
        return dict(
            analysis=dict(
                summary="Brak podstaw do prognozy.",
                mechanisms=[],
                missing_data=["Konsensus"],
                evidence_ids=[uid],
                scenarios=[
                    dict(title=t, conditions="Jeśli zmieni się marża")
                    for t in ("A", "B")
                ],
            )
        )

    monkeypatch.setattr(lc.claude_analysis, "analyze", cloud)
    monkeypatch.setenv("CLARITY_CLOUD_AI_ENABLED", "0")
    result = run(lc.explain(uid, weights, registry))
    assert (
        result["context"]["historical_data"]["NVDA"]["5"]["status"]
        == "insufficient_evidence"
    )
    assert run(lc.explain(uid, weights, registry, "claude"))["analysis"] is None
    assert not requests
    monkeypatch.setenv("CLARITY_CLOUD_AI_ENABLED", "1")
    assert run(lc.explain(uid, weights, registry, "claude"))["analysis"]["summary"]
    assert run(lc.explain(uid, {"AAPL": 1}, registry, "claude"))["cached"]
    assert len(requests) == 1 and "AAPL" not in str(requests)
    assert requests[0]["portfolio_exposure"] is None


def test_model_failures_and_numerical_invention(feed, monkeypatch):
    _, registry, weights = feed
    uid = run(lc.headlines(weights, registry))["items"][0]["id"]

    async def unavailable(*args):
        raise RuntimeError("secret")

    monkeypatch.setenv("CLARITY_CLOUD_AI_ENABLED", "1")
    monkeypatch.setattr(lc.claude_analysis, "analyze", unavailable)
    monkeypatch.setattr(lc.newsroom, "extract", unavailable)
    for mode in ["local", "claude"]:
        result = run(lc.explain(uid, weights, registry, mode))
        assert result["status"] == "provider_unavailable" and "secret" not in str(
            result
        )
    raw = dict(
        summary="Wzrost o 24%",
        mechanisms=[],
        missing_data=[],
        evidence_ids=[uid],
        scenarios=[dict(title=t, conditions="warunek") for t in ("A", "B")],
    )
    with pytest.raises(ValueError, match="numeric"):
        lc._validated(raw, {"event": {}, "evidence_ids": [uid]})


def test_cache_persists_without_model_retry(feed, monkeypatch):
    _, registry, weights = feed
    uid = run(lc.headlines(weights, registry))["items"][0]["id"]
    calls = []

    async def cloud(payload):
        calls.append(True)
        return dict(
            analysis=dict(
                summary="Brak danych",
                mechanisms=[],
                missing_data=["Konsensus"],
                evidence_ids=[uid],
                scenarios=[
                    dict(title=t, conditions="Jeśli zmieni się marża")
                    for t in ("A", "B")
                ],
            )
        )

    monkeypatch.setattr(lc.claude_analysis, "analyze", cloud)
    monkeypatch.setenv("CLARITY_CLOUD_AI_ENABLED", "1")
    assert run(lc.explain(uid, weights, registry, "claude"))["analysis"]
    lc.intelligence.cache.clear()
    result = run(lc.explain(uid, weights, registry, "claude"))
    assert result["cached"] and len(calls) == 1
    with pytest.raises(ValueError):
        lc._validated(
            dict(result["analysis"], summary="Z pewnością nastąpi wzrost"),
            {"event": {}, "evidence_ids": [uid]},
        )
