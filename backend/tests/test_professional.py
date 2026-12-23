import asyncio
from datetime import UTC, datetime, timedelta

import live
import live_context as lc
import news_events
import portfolio_profile
import pytest
import store

REG = {
    "NVDA": {
        "ticker": "NVDA",
        "name": "NVIDIA",
        "kind": "equity",
        "currency": "USD",
        "sector": "Technology",
    },
    "SPY": {"ticker": "SPY", "name": "SPDR fund", "kind": "etf", "currency": "USD"},
}


@pytest.fixture
def clock(tmp_path, monkeypatch):
    at = datetime.now(UTC) - timedelta(seconds=1)
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "intelligence.sqlite"))
    monkeypatch.setattr(lc, "instant", lambda: at)
    return at


def article(at, title="NVIDIA earnings", source="Test"):
    return {
        "title": title,
        "source": source,
        "published_at": at.isoformat(),
        "url": "https://example.test/a",
    }


def test_dashboard_profile_and_capital(clock, monkeypatch):
    weights = {"NVDA": 0.2, "SPY": 0.8}

    async def snapshot(_):
        return REG, {"weights": weights, "snapshot_id": "sample", "missing": []}

    monkeypatch.setattr(live, "browser_snapshot", snapshot)
    (uid,) = lc.archive_articles([article(clock)])
    req = live.BrowserNews(visible_positions=weights)

    def feed():
        return asyncio.run(live.browser_news(req))

    before = feed()
    holding = {
        "fund": "SPY",
        "weights": {"NVDA": 0.1},
        "partial": True,
        "observed_at": clock.isoformat(),
        "evidence": "synthetic control",
    }
    store.archive("holdings", {"sample": holding})
    value = feed()
    profile = value["portfolio_profile"]
    assert before["portfolio_profile"]["profile_id"] != profile["profile_id"]
    assert profile["capital_hhi"] == pytest.approx(0.68)
    assert profile["listing_allocations"]["sector"] == {
        "Technology": 0.2,
        "unknown": 0.8,
    }
    # Headline-only test data must not be presented as a completed assessment.
    assert value["items"] == []
    assert value["unassessed_count"] == 1
    assert value["unassessed_items"][0]["assessment_status"] == "insufficient_evidence"
    capital = value["unassessed_items"][0]["capital"]
    assert capital["identified"] == pytest.approx(0.28)
    assert capital["linked_positions"] == 1 and capital["incomplete_funds"] == ["SPY"]
    assert capital["expected_return"] is None
    assert "capital" not in store.get_record(news_events.EVENTS, uid)
    assert (
        portfolio_profile.build(REG, weights, weights, "new")["profile_id"]
        != profile["profile_id"]
    )
    assert portfolio_profile.build(REG, weights, {}, "old")["capital_hhi"] is None
    assert portfolio_profile.build(REG, {}, {}, "empty")["status"] == "empty"
    direct = lc._article(article(clock, "SPY and NVIDIA earnings"))
    item = lc._exposure(direct, weights, REG, lc._index(REG), [], [holding])
    assert item["capital"]["identified"] == 1 and item["capital"]["via_funds"] == 0


def test_timestamp_bump_and_reprint_do_not_revive(clock):
    old = clock - timedelta(hours=31)
    (uid,) = lc.archive_articles([article(old)])
    lc.archive_articles([article(clock), article(clock, source="Another")])
    item = next(i for i in lc.recent_items({}, {}) if i["id"] == uid)
    assert (
        item["timeline"] == "historical" and item["stale"] and not item["is_correction"]
    )
    assert item["effective_publication"] == old.isoformat()
    lc.archive_articles([article(clock + timedelta(hours=1))])  # future rejected
    assert len(store.records(news_events.ARTICLES)) == 2


def test_text_revision_retains_first_publication(clock):
    old = clock - timedelta(days=9)
    (uid,) = lc.archive_articles([article(old)])
    lc.archive_articles([article(clock, "NVIDIA earnings corrected")])
    (item,) = lc.recent_items({}, {})
    assert item["timeline"] == "developing" and item["published"] == old.isoformat()
    assert item["id"] == uid and item["last_text_update"] == clock.isoformat()


def test_source_retry_survives_restart(clock, monkeypatch):
    import newsroom

    attempts = []

    async def collect(source):
        attempts.append(source)
        if len(attempts) <= 2:
            raise newsroom.IntegrationUnavailable("429")
        return []

    async def feed(*args):
        pass

    monkeypatch.setattr(newsroom, "collect", collect)
    monkeypatch.setattr(newsroom, "feed", feed)
    monkeypatch.setattr(newsroom, "monitor", {})

    def poll(minutes):
        return asyncio.run(
            newsroom.poll_source("fed", clock + timedelta(minutes=minutes))
        )

    assert poll(0)["consecutive_errors"] == 1
    newsroom.monitor.clear()
    assert poll(14)["deferred"]
    assert poll(15)["consecutive_errors"] == 2 and poll(44)["deferred"]
    assert poll(45)["retry_after"] is None and len(attempts) == 3


def test_market_panel_and_holdout(clock):
    import live_features
    import market_sensitivity as ms
    import numpy as np

    registry = {k: dict(v, providers={"eod": k + ".US"}) for k, v in REG.items()}
    weights = {"NVDA": 0.4, "SPY": 0.6}
    cutoff = clock - timedelta(days=4)
    today = clock.date()

    def model():
        return ms.context(weights, registry, cutoff, today)

    assert model()["reason"] == "missing_cached_history"

    def put(symbol, moves):
        series = np.cumprod([1.0, *(1 + moves)]) * 100
        bars = {
            str(cutoff.date() - timedelta(days=len(series) - i)): {"price": float(p)}
            for i, p in enumerate(series)
        }
        bars[str(cutoff.date())] = {"price": 9999}  # must be excluded
        store.archive(
            "live_bars",
            {
                f"{live_features.VERSION}:EODHD:{symbol}.US": {
                    "source": "EODHD",
                    "symbol": symbol + ".US",
                    "retrieved": clock.isoformat(),
                    "bars": bars,
                }
            },
        )

    x = np.random.default_rng(42).normal(0, 0.01, 180)
    put("SPY", x)
    put("NVDA", x * 2)
    result = model()
    assert (
        result["observations"] == 180 and result["through"] < cutoff.date().isoformat()
    )
    assert result["assets"]["NVDA"]["beta"] == pytest.approx(2)
    portfolio = result["portfolio"]
    assert portfolio["beta"] == pytest.approx(1.4) and portfolio["hc1_se"] < 1e-10
    assert portfolio["test_mae"] < portfolio["mean_baseline_mae"]
    put("NVDA", np.r_[x[:-30] * 2, -x[-30:]])
    assert model()["assets"]["NVDA"]["test_mae"] == pytest.approx(
        np.mean(3 * abs(x[-30:]))
    )
    assert model()["portfolio"]["hc1_se"] > 0
    registry["NVDA"]["currency"] = "EUR"
    assert model()["portfolio"] is None
    registry["NVDA"]["currency"] = "USD"
    for moves in (x[:89], np.zeros_like(x), np.r_[x[1:], 0.6]):
        put("SPY", moves)
        assert model()["portfolio"] is None


def test_conflicting_directions_do_not_choose_first_claim(clock):
    import economic_intelligence as econ

    row = lc._article(article(clock))
    event = lc._exposure(row, {"NVDA": 1}, REG, lc._index(REG), [], [])
    event["semantic"] = {
        "claims": [
            {
                "kind": "hypothesis",
                "subject": "NVDA",
                "article_id": "test",
                "direction": d,
                "horizon": h,
                "statement": "unilateral",
            }
            for d, h in [("positive", "days"), ("negative", "months")]
        ]
    }
    result = econ.enrich(event, {"NVDA": 1}, REG)
    (asset,) = result["affected_assets"]
    assert asset["direction"] == "mixed" and asset["horizon"] == "unknown"
    assert (
        asset["reason"] != "unilateral" and result["surprise"]["standardized"] is None
    )
    assert (
        result["transmission"]["id"] == "earnings" and result["return_evidence"] == "C"
    )


def test_plans():
    import professional_benchmark as cases

    rows = list(cases.routing())
    assert len({q for q, *_ in rows}) >= 30
    assert not [r for r in rows if not r[1]]


def test_public_cpi_does_not_substitute_other_news(clock):
    lc.archive_articles([article(clock)])
    assert not lc.public_event_items(
        REG, question="Interpret the latest US CPI release"
    )
    lc.archive_articles([article(clock, "Consumer Price Index report", "Synthetic")])
    (result,) = lc.public_event_items(
        REG, question="Interpret the latest US CPI release"
    )
    assert result["source"] == "Synthetic"


def test_guarded_claims_and_fallback():
    import chat_guard
    import portfolio_chat
    import transmission

    assert "unsupported_surprise" in chat_guard.validate(
        "Earnings beat expectations.", {}
    )
    evidence = {"event": {"title": "USD 5 million"}, "evidence_ids": ["a"]}
    bad = {
        "summary": "USD 5 billion",
        "mechanisms": [],
        "missing_data": ["Brak danych"],
        "evidence_ids": ["a"],
        "scenarios": [
            {"title": t, "conditions": "Jeśli zmieni się koszt długu"}
            for t in ("Test", "Drugi")
        ],
    }
    with pytest.raises(ValueError, match="magnitude"):
        lc._validated(bad, evidence)
    event = {"title": "NVIDIA earnings", "category": "earnings"}
    event["conditional_channel"] = transmission.note(event)
    result = portfolio_chat.safe_summary(
        {"zdarzenie": event}, "offline", {"mode": "EVENT_ANALYSIS"}
    )
    assert event["conditional_channel"]["watch"] in result["answer"]
    assert result["status"] == "partial_data"


def test_accounting_filter_and_period():
    import financial_analysis as fa

    def metric(value):
        return {
            "start": "2024-01-01",
            "value": value,
            "quality": "reported",
            "unit": "USD",
        }

    p = {
        "status": "partial",
        "method": "us_gaap_annual_usd_v2",
        "observed_at": "2024-12-31",
        "registry": {"kind": "equity", "sector": "Industrials"},
        "metrics": {"capex": metric(12), "revenue": metric(120)},
    }
    assert fa.valuation(p, {})["ratios"]["capex_to_revenue"]["value"] == pytest.approx(
        0.1
    )
    p["metrics"]["capex"]["start"] = "2024-02-01"
    assert not fa.valuation(p, {})["ratios"]
    for sector in ("Banks", "Insurance", None, "REIT"):
        p["registry"]["sector"] = sector
        assert fa.valuation(p, {})["status"] == "insufficient_evidence"


def test_calendar_condition_and_scope():
    import chat_router
    import economic_calendar
    import portfolio_chat

    row = economic_calendar._conditional_release(
        {"title": "Consumer Price Index", "scheduled_at": "2025-01-02T13:30:00Z"}
    )
    assert row["actual"] is None and row["conditional_channel"]["id"] == "inflation"
    facts = {"tool_calendar_0": {"status": "success", "source": "BLS", "items": [row]}}
    assert "Scenariusz warunkowy" in portfolio_chat.calendar_summary(facts)
    assert "conditional_channel" not in economic_calendar._conditional_release(
        {"title": "Other"}
    )
    plan = chat_router.route(
        "Omów wiadomość: Buy NVDA for my portfolio", [], ["NVDA"], {}, event_id="test"
    )
    assert plan["mode"] == "EVENT_ANALYSIS"
    plan = chat_router.route(
        "Jak wpłynie to na mój portfel?", [], ["NVDA"], {}, event_id="test"
    )
    assert plan["mode"] == "PORTFOLIO_ANALYSIS"
    assert "news" not in {row["tool"] for row in plan["calls"]}
