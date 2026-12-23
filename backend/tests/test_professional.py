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


def test_timestamp_bump_and_reprint_do_not_revive(clock):
    old = clock - timedelta(hours=31)
    uid, = lc.archive_articles([article(old)])
    lc.archive_articles([article(clock), article(clock, source="Another")])
    item = next(i for i in lc.recent_items({}, {}) if i["id"] == uid)
    assert item["timeline"] == "historical" and item["stale"] and not item["is_correction"]
    assert item["effective_publication"] == old.isoformat()
    lc.archive_articles([article(clock + timedelta(hours=1))])  # future rejected
    assert len(store.records(news_events.ARTICLES)) == 2


def test_text_revision_retains_first_publication(clock):
    old = clock - timedelta(days=9)
    uid, = lc.archive_articles([article(old)])
    lc.archive_articles([article(clock, "NVIDIA earnings corrected")])
    item, = lc.recent_items({}, {})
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
        return asyncio.run(newsroom.poll_source("fed", clock + timedelta(minutes=minutes)))
    assert poll(0)["consecutive_errors"] == 1
    newsroom.monitor.clear()
    assert poll(14)["deferred"]
    assert poll(15)["consecutive_errors"] == 2 and poll(44)["deferred"]
    assert poll(45)["retry_after"] is None and len(attempts) == 3
