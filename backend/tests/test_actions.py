import pytest
import actions
import asyncio


def test_events_identity_and_validation():
    row = {"date": "2024-01-03", "split": "1/10"}
    assert len(actions.parse("splits", "A.US", [row, row])) == 1
    with pytest.raises(ValueError):
        actions.parse("splits", "A.US", [row, dict(row, split="2/1")])
    with pytest.raises(ValueError):
        actions.parse("splits", "A.US", [dict(row, split="1/0")])
    with pytest.raises(ValueError):
        actions.parse(
            "earnings",
            "A.US",
            {"earnings": [{"code": "B.US", "report_date": row["date"]}]},
        )
    assert (
        actions.parse(
            "div",
            "A.US",
            [dict(row, value=1, currency="USD", paymentDate="2024-02-01")],
        )[0]["payment"]
        == "2024-02-01"
    )


def test_partial_recovery_and_cache(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "events.db"))
    monkeypatch.setenv("EODHD_API_KEY", "fixture")
    calls = []

    async def fetch(url, params):
        calls.append(url)
        if "earnings" in url:
            if len(calls) == 3:
                raise actions.providers.IntegrationUnavailable()
            return {"earnings": [dict(report_date="2025-01-01", code="A.US")]}
        return []

    monkeypatch.setattr(actions.providers, "fetch", fetch)

    def get():
        return asyncio.run(
            actions.refresh(
                "a", dict(kind="equity", currency="USD", providers={"eod": "A.US"})
            )
        )

    assert get()["missing"] == ["earnings"]
    assert get()["status"] == "success"
    assert get()["items"][0]["kind"] == "earnings"
    assert len(calls) == 6
