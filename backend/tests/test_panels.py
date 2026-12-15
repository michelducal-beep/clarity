import asyncio
from datetime import datetime, UTC, timedelta
import pytest
import regimes
import research_lab as lab


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "panel.db"))


def test_vintage_and_failure(monkeypatch):
    today = datetime.now(UTC).date()

    async def fetch(url, params, raw):
        return f"observation_date,{params['id']}\n{today},3\n{today + timedelta(days=1)},8".encode()

    monkeypatch.setattr(regimes.providers, "fetch", fetch)
    report = asyncio.run(regimes.refresh())
    assert report["curve_10y_2y_pp"] == 0 and report["series"]["DFF"]["value"] == 3
    assert report["cpi_yoy_fraction"] is None
    prior = regimes.store.get_record("macro_v1", "DFF")
    regimes.store.archive("macro_v1", {"DFF": dict(prior, failed=True)})

    async def bad(*a, **kw):
        return b"DATE,OTHER"

    monkeypatch.setattr(regimes.providers, "fetch", bad)
    assert asyncio.run(regimes.refresh())["series"]["DFF"]["status"] == "stale"


def test_reactions_without_interpolation():
    rows = lab.synthetic(5)
    assert lab.reactions(rows)["path_count"] == 0
    sample = [
        lab.Observation.model_validate(
            dict(
                r.model_dump(),
                path=[0, -0.2, 0, 0, 0, r.asset_return],
                benchmark_path=[0, 0, 0, 0, 0, r.benchmark_return],
            )
        )
        for r in rows[:10]
    ]
    result = lab.reactions(sample)
    assert result["paths"][0]["recovery_session"] == 2
    assert result["asset_path"]["median"][1] == -0.2
    with pytest.raises(ValueError):
        lab.Observation.model_validate(dict(sample[0].model_dump(), path=[0]))
    lab.ingest(lab.Batch(rows=rows))
    req = lab.Trial(
        category="earnings",
        asset="NVDA",
        benchmark="SPY",
        hypothesis="test recent comparables",
    )
    result = lab.experiment(req)
    assert result["validation"]["end"] < result["test"]["start"]
    assert lab.trials()[0]["id"] == result["id"]
