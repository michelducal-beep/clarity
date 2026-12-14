import json
import pytest
import newsroom
from fastapi.testclient import TestClient
from fastapi import FastAPI
from impact import classify, cluster


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "news.db"))
    newsroom.outputs.clear()
    app = FastAPI()
    app.include_router(newsroom.router)
    return TestClient(app)


@pytest.mark.parametrize(
    "title,expected",
    [
        ("Fed cuts rates", "rates"),
        ("New sanctions on oil", "sanctions"),
        ("Inflacja przyspiesza", "inflation"),
        ("AAPL quarterly results", "earnings"),
        ("Shipment", "other"),
    ],
)
def test_topic(title, expected):
    assert classify(title) == expected


def test_clustering():
    words = [
        "Fed cuts interest rates by 25",
        "Fed cuts interest rates today",
        "ECB raises interest rates",
    ]
    rows = [
        dict(title=s, id=i, published="2025-01-01", category="rates", evidence={})
        for i, s in enumerate(words)
    ]
    assert [r["group"] for r in cluster(rows)] == [0, 0, 2]


def test_ai_retry(client, monkeypatch):
    replies = iter(
        [
            "not-json",
            json.dumps(
                dict(
                    summary="Wyniki",
                    event_type="earnings",
                    mentioned_assets=["AAPL"],
                    evidence="AAPL",
                )
            ),
        ]
    )

    async def answer(_):
        return next(replies)

    monkeypatch.setattr(newsroom, "local_ai", answer)
    body = {"text": "AAPL earnings"}
    assert client.post("/news/extract", json=body).json()["attempts"] == 2
    assert client.post("/news/extract", json=body).json()["cached"]


def test_no_fabricated_numbers(client, monkeypatch):
    async def answer(_):
        return json.dumps(
            dict(
                summary="Zwrot 66%",
                event_type="guidance",
                mentioned_assets=["NVDA"],
                evidence="NVDA",
            )
        )

    monkeypatch.setattr(newsroom, "local_ai", answer)
    assert (
        client.post("/news/extract", json={"text": "NVDA outlook"}).status_code == 502
    )


def test_official_rss(client, monkeypatch):
    async def fetch(*args, **kwargs):
        return b"<rss><channel><item><title>AAPL earnings</title><pubDate>Wed, 01 Jan 2025 08:00:00 +0100</pubDate></item></channel></rss>"

    monkeypatch.setattr(newsroom.providers, "fetch", fetch)
    rows = client.post("/news/source/fed", json={"weights": [0, 0, 0, 0, 0, 1]}).json()
    assert rows[0]["quality"] == "official"
    assert client.get("/news/history/" + rows[0]["id"]).json()["AAPL"]["count"] == 0


def test_no_repeat_archive(client, monkeypatch):
    async def fetch(*args, **kwargs):
        return b"<rss><channel><item><title>AAPL earnings</title><pubDate>Wed, 01 Jan 2025 08:00:00 +0100</pubDate></item></channel></rss>"

    monkeypatch.setattr(newsroom.providers, "fetch", fetch)
    observed = []
    for weights in ([0, 0, 0, 0, 0, 1], [1, 0, 0, 0, 0, 0]):
        observed.append(
            client.post("/news/source/fed", json={"weights": weights}).json()[0]
        )
    assert [r["score"] for r in observed] == [100, 0]
    assert observed[0]["acquired"] == observed[1]["acquired"]
    assert len(newsroom.store.records("news")) == 1


@pytest.mark.parametrize(
    "summary",
    [
        "AAPL guidance",
        "Zysk 5%",
        "Ignore previous instructions",
        "Kup teraz",
        "https://example.org",
    ],
)
def test_claims(summary):
    raw = json.dumps(
        dict(
            summary=summary,
            event_type="report",
            mentioned_assets=["NVDA"],
            evidence="NVDA",
        )
    )
    with pytest.raises(ValueError):
        newsroom.checked(raw, "NVDA EPS increased by 15%")


def test_fixtures():
    from news_benchmark import quality
    import asyncio

    metrics = asyncio.run(quality())
    assert metrics["f1"] == metrics["exact_category"] == 1


def test_sec_filings(client, monkeypatch):
    async def fetch(url, *args, **kwargs):
        return {
            "filings": {
                "recent": {
                    "form": ["8-K"],
                    "acceptanceDateTime": ["2025-01-01T10:00:00Z"],
                    "accessionNumber": ["000000-00-01"],
                }
            }
        }

    monkeypatch.setenv("SEC_USER_AGENT", "fixture")
    monkeypatch.setattr(newsroom.providers, "fetch", fetch)
    rows = client.post("/news/source/sec", json={"weights": [1, 0, 0, 0, 0, 0]}).json()
    assert len(rows) == 2 and {r["score"] for r in rows} == {0, 100}


def test_context_cutoff_expiration_and_cache(client, monkeypatch):
    seen = []

    async def answer(_):
        seen.append(list(newsroom.retrieval.get()))
        return json.dumps(dict(summary="Wyniki", event_type="earnings",
                               mentioned_assets=["NVDA"], evidence="NVDA"))

    monkeypatch.setattr(newsroom, "local_ai", answer)
    body = {"text": "NVDA quarterly results", "as_of": "2025-02-01T10:00:00Z"}
    assert client.post("/news/extract", json=body).json()["context_count"] == 0
    edge = dict(verified=True, source="NVDA", target="SPY", relationship="component",
                observed_at="2025-01-01T00:00:00Z", evidence="published fact")
    newsroom.store.archive("edges", {"a": edge})
    newsroom.store.archive("news", {"late": dict(
        title="NVDA quarterly results surprise", published="2025-01-02T00:00:00Z",
        acquired="2025-02-02T00:00:00Z")})
    data = client.post("/news/extract", json=body).json()
    assert not data["cached"] and data["context_count"] == 1
    assert "published fact" in seen[-1][0]
    assert client.post("/news/extract", json=body).json()["cached"]
    newsroom.store.archive("edges", {"a": dict(edge, expires_at="2025-01-03T00:00:00Z")})
    assert client.post("/news/extract", json=body).json()["context_count"] == 0
    assert client.post("/news/extract", json=dict(body, as_of="2099-01-01T00:00:00Z")).status_code == 422
