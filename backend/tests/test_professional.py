import asyncio
from datetime import datetime, timedelta, timezone

import pytest

import live
import live_context as lc
import news_events
import portfolio_profile
import store

REG = {"NVDA": dict(ticker="NVDA", name="NVIDIA", kind="equity", currency="USD", sector="Technology"),
       "SPY": dict(ticker="SPY", name="SPDR fund", kind="etf", currency="USD")}


@pytest.fixture
def clock(tmp_path, monkeypatch):
    at = datetime.now(timezone.utc) - timedelta(seconds=1)
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "intelligence.sqlite"))
    monkeypatch.setattr(lc, "instant", lambda: at)
    return at


def article(at, title="NVIDIA earnings", source="Test"):
    return dict(title=title, source=source, published_at=at.isoformat(), url="https://example.test/a")


def test_dashboard_profile_and_capital(clock, monkeypatch):
    weights = {"NVDA": .2, "SPY": .8}
    async def snapshot(_):
        return REG, dict(weights=weights, snapshot_id="sample", missing=[])
    monkeypatch.setattr(live, "browser_snapshot", snapshot)
    uid, = lc.archive_articles([article(clock)])
    req = live.BrowserNews(visible_positions=weights)
    def feed():
        return asyncio.run(live.browser_news(req))
    before = feed()
    holding = dict(fund="SPY", weights={"NVDA": .1}, partial=True,
                   observed_at=clock.isoformat(), evidence="synthetic control")
    store.archive("holdings", {"sample": holding})
    value = feed()
    profile = value["portfolio_profile"]
    assert before["portfolio_profile"]["profile_id"] != profile["profile_id"]
    assert profile["capital_hhi"] == pytest.approx(.68)
    assert profile["listing_allocations"]["sector"] == {"Technology": .2, "unknown": .8}
    capital = value["items"][0]["capital"]
    assert capital["identified"] == pytest.approx(.28)
    assert capital["linked_positions"] == 1 and capital["incomplete_funds"] == ["SPY"]
    assert capital["expected_return"] is None
    assert "capital" not in store.get_record(news_events.EVENTS, uid)
    assert portfolio_profile.build(REG, weights, weights, "new")["profile_id"] != profile["profile_id"]
    assert portfolio_profile.build(REG, weights, {}, "old")["capital_hhi"] is None
    assert portfolio_profile.build(REG, {}, {}, "empty")["status"] == "empty"
    direct = lc._article(article(clock, "SPY and NVIDIA earnings"))
    item = lc._exposure(direct, weights, REG, lc._index(REG), [], [holding])
    assert item["capital"]["identified"] == 1 and item["capital"]["via_funds"] == 0
