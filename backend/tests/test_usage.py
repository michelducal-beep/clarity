import asyncio
from concurrent.futures import ThreadPoolExecutor

import pytest

import claude_analysis
import transport
import usage


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "usage.db"))
    usage.overview(["Claude"])


def test_atomic_limits(monkeypatch):
    monkeypatch.setenv("CLARITY_CLAUDE_DAY_LIMIT", "5")
    monkeypatch.setenv("CLARITY_CLAUDE_MONTH_LIMIT", "3")

    def attempt(_):
        try:
            ticket = usage.charge("Claude")
        except usage.BudgetExceeded:
            return False
        usage.charge("Claude", ticket, dict(input_tokens=42, output_tokens=9))
        return True

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(attempt, range(16))) == 3
    row = usage.overview(["Claude"])["providers"]["Claude"]
    assert (
        row["month"]
        == row["day"]
        == dict(calls=3, input_tokens=126, output_tokens=27, metered_responses=3)
    )
    assert row["cost"] is None
    monkeypatch.setenv("CLARITY_CLAUDE_MONTH_LIMIT", "")
    monkeypatch.setenv("CLARITY_CLAUDE_DAY_LIMIT", "3")
    assert not attempt(None)


def test_block_before_network(monkeypatch):
    monkeypatch.setenv("CLARITY_TWELVE_DATA_DAY_LIMIT", "0")
    monkeypatch.setenv("CLARITY_CLAUDE_MONTH_LIMIT", "-1")
    monkeypatch.setenv("CLARITY_CLOUD_AI_ENABLED", "1")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setenv("ANTHROPIC_MODEL", "test")

    def blocked(*args, **kwargs):
        pytest.fail("Network request attempted")

    monkeypatch.setattr(transport.httpx.AsyncClient, "stream", blocked)
    monkeypatch.setattr(transport.httpx.AsyncClient, "post", blocked)
    with pytest.raises(transport.IntegrationUnavailable, match="429"):
        asyncio.run(
            transport.fetch(
                "https://api.twelvedata.com/quote", {"symbol": "fixture-limit"}
            )
        )
    with pytest.raises(usage.BudgetExceeded):
        asyncio.run(claude_analysis.analyze({"title": "test"}))
