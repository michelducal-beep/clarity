import asyncio
from datetime import datetime, UTC, timedelta
import pytest
import recovery
import store
import nightly


@pytest.fixture(autouse=True)
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "data.sqlite3"))
    for name in ("ANALYSIS", "MACRO", "PROFILES"):
        monkeypatch.setenv("LIVE_DAILY_" + name, "0")


def test_restore_and_retention(monkeypatch):
    store.archive("book", {"x": dict(value=1)})
    copy = recovery.backup()
    store.archive("book", {"x": dict(value=2)})
    other = recovery.restore(copy)
    assert store.get_record("book", "x")["value"] == 2
    assert other != recovery.source()
    with monkeypatch.context() as m:
        m.setenv("CLARITY_DB", str(other))
        assert store.get_record("book", "x")["value"] == 1
    for i in range(10):

        class Clock:
            @staticmethod
            def now(zone):
                return datetime(2026, 1, i + 1, tzinfo=zone)

        monkeypatch.setattr(recovery, "datetime", Clock)
        assert recovery.backup(True) == recovery.backup(True)
    assert len(list(copy.parent.glob("*auto*.sqlite3"))) == 7 and copy.exists()
    copy.write_bytes(b"bad")
    with pytest.raises(ValueError):
        recovery.restore(copy)


def test_close_recovery(monkeypatch):
    calls = []

    async def compute(*args):
        calls.append(True)
        if len(calls) == 1:
            raise RuntimeError("redacted")
        return dict(
            status="success",
            metrics=dict(
                stress_score=10 if len(calls) == 2 else 50,
                volatility=0.15,
                capital_hhi=0.5,
            ),
        )

    monkeypatch.setattr(nightly.live_features, "analyze", compute)
    monkeypatch.setenv("LIVE_DAILY_ANALYSIS", "1")
    t = datetime.now(UTC)
    for _ in range(3):
        asyncio.run(nightly.close_jobs({"A": 1}, {}, t))
    assert len(calls) == 2
    rows = asyncio.run(nightly.close_jobs({"A": 1}, {}, t + timedelta(days=1)))
    assert rows[0]["category"] == "stress_score" and len(rows) == 1
    assert "redacted" not in str(store.records(nightly.JOBS))
