import asyncio
import json
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

import live_features as lf

reg = {
    "A": {"kind": "equity", "currency": "USD", "providers": {"eod": "A.US"}},
    "B": {"kind": "crypto", "providers": {"coingecko": "bitcoin"}},
}
today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
days = [today - timedelta(days=k) for k in range(160, 0, -1)]


def test_twelve_daily_history_checks_adjustment_and_listing(monkeypatch):
    payload = {"meta": {"symbol": "NVDA", "interval": "1day", "currency": "USD", "mic_code": "XNGS"},
               "values": [{"datetime": "2025-01-03", "close": "101.25"}]}

    async def fetch(url, params):
        assert url.endswith("/time_series")
        assert params["adjust"] == "all" and params["interval"] == "1day"
        assert "mic_code" not in params
        return payload

    monkeypatch.setenv("TWELVE_DATA_API_KEY", "fixture")
    monkeypatch.setattr(lf.providers, "fetch", fetch)
    assert asyncio.run(lf.twelve_history("XNAS:NVDA", "2025-01-01", "2025-01-04")) == {
        "2025-01-03": {"price": 101.25}
    }
    payload["meta"]["mic_code"] = "XNYS"
    with pytest.raises(ValueError, match="USD listing"):
        asyncio.run(lf.twelve_history("XNAS:NVDA", "2025-01-01", "2025-01-04"))


@pytest.fixture
def source(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("CLARITY_DB", str(tmp_path / "prices.db"))
    monkeypatch.setenv("COINGECKO_API_KEY", "mock")
    monkeypatch.setenv("EODHD_API_KEY", "mock")
    requests = []

    async def fetch(url, *args):
        requests.append(url)
        if "coingecko" in url:
            return {
                "prices": [[d.timestamp() * 1000, 100 + i] for i, d in enumerate(days)]
                + [[today.timestamp() * 1000, 1]]
            }
        return [
            {"date": str(d.date()), "adjusted_close": 100 + i}
            for i, d in enumerate(days)
        ]

    monkeypatch.setattr(lf.providers, "fetch", fetch)
    return requests


def run(weights, after=None):
    return asyncio.run(lf.analyze(weights, reg, after=after))


def test_aligned_comparison_no_fictitious_diversification(source):
    result = run({"A": 1}, {"A": 0.5, "B": 0.5})
    assert result["status"] == "success"
    assert result["after"]["metrics"]["diversification_score"] == 0
    assert result["metrics"]["capital_hhi"] == 1
    assert result["delta"]["capital_hhi"] == -0.5
    assert result["charts"]["index"][-1] == pytest.approx(259)
    assert result["as_of"] == str(days[-1].date())
    assert result["observations"] == 159
    assert len(source) == 2
    assert run({"B": 1})["annualization"] == 365
    assert len(source) == 2
    assert "mock" not in json.dumps(result)


def test_no_fallback_or_unknown_listing(source, monkeypatch):
    for w in ({"A": 0.5}, {"X": 1}, {"A": -1}, {"A": np.nan}, {"B": True}):
        assert run(w)["status"] == "invalid"
    assert not source

    async def fail(*args):
        raise lf.providers.IntegrationUnavailable()

    monkeypatch.setattr(lf.providers, "fetch", fail)
    assert run({"A": 1})["status"] == "provider_unavailable"


def test_constant_data():
    prices = {str(d.date()): 100 for d in days}
    result = lf.compute({"A": prices}, {"A": 1}, None, reg, today.date())
    assert result["metrics"]["volatility"] == 0
    assert result["metrics"]["diversification_score"] is None
    assert result["metrics"]["correlation"] == [[None]]


def test_stale_not_silent(source, monkeypatch):
    assert run({"A": 1})["status"] == "success"
    uid = f"{lf.VERSION}:EODHD:A.US"
    cached = lf.store.get_record("live_bars", uid)
    cached["checked"] = "2020-01-01"
    lf.store.archive("live_bars", {uid: cached})

    async def broken(*args):
        return [{"date": "2024-01-01", "adjusted_close": -1}]

    monkeypatch.setattr(lf.providers, "fetch", broken)
    result = run({"A": 1})
    assert result["status"] == "stale"
    assert result["sources"]["A"]["stale"]
    assert lf.store.get_record("live_bars", uid) == cached


def test_future_prices_ignored_and_euler_sum():
    prices = {str(d.date()): 100 + i for i, d in enumerate(days)}
    prices[str(today.date())] = 9000000000
    result = lf.compute(
        {"A": prices, "B": prices}, {"A": 0.3, "B": 0.7}, None, reg, today.date()
    )
    assert result["charts"]["index"][-1] == pytest.approx(259)
    assert sum(result["metrics"]["contributions"]) == pytest.approx(
        result["metrics"]["volatility"]
    )
    assert result["charts"]["sentiment"][79] is None
    assert 0 <= result["metrics"]["sentiment_proxy"] <= 100


def test_sensitivity_conserves_capital():
    prices = {str(d.date()): 100 + i for i, d in enumerate(days)}
    weights = {"A": 0.8, "B": 0.2}
    result = lf.compute({"A": prices, "B": prices}, weights, None, reg, today.date())
    check = result["sensitivity"]
    assert check["weights"] == pytest.approx({"A": 0.75, "B": 0.25})
    assert weights["A"] == 0.8 and check["leader"] == "A"
    assert check["metrics"]["capital_hhi"] < result["metrics"]["capital_hhi"]
    assert check["metrics"]["diversification_score"] == pytest.approx(0)


def test_spy_comparison_and_digest_cache(source, monkeypatch):
    import comparisons

    report = asyncio.run(comparisons.compare({"A": 1}, reg, "SPY"))
    assert report.beta == pytest.approx(1) and report.correlation == pytest.approx(1)
    assert report.excess_fraction == 0 and report.rolling_correlation[58] is None
    original = run({"A": 1})

    def fail(*args):
        raise AssertionError("Recomputation despite matching digest")

    monkeypatch.setattr(lf, "compute", fail)
    assert run({"A": 1})["input_id"] == original["input_id"]


def test_crypto_rolls_full_window_each_day(source):
    yesterday = today.date() - timedelta(days=1)
    old, _ = asyncio.run(lf.history("CoinGecko", "bitcoin", yesterday))
    new, fallback = asyncio.run(lf.history("CoinGecko", "bitcoin", today.date()))
    assert not fallback and len(new["bars"]) == len(old["bars"]) + 1
    assert max(new["bars"]) == str(yesterday)


def test_screen_and_statistical_controls(source):
    rng = np.random.default_rng(42)
    series = {}
    for key in reg:
        provider, symbol = lf.mapping(reg[key])
        values = np.cumprod(1 + rng.normal(0, 0.01, len(days))) * 100
        series[key] = {str(d.date()): float(v) for d, v in zip(days, values)}
        lf.store.archive(
            "live_bars",
            {
                key: dict(
                    source=provider,
                    symbol=symbol,
                    version=lf.VERSION,
                    bars={d: dict(price=v) for d, v in series[key].items()},
                )
            },
        )
    result = lf.screen({"A": 1.0}, reg, today.date())
    assert result["tested"] == 1 and result["items"][0]["asset"] == "B"
    metrics = lf.compute(series, {"A": 0.5, "B": 0.5}, None, reg, today.date())[
        "metrics"
    ]
    assert sum(metrics["factor_risk"]) == pytest.approx(1)
    assert metrics["stress_correlations"] is None
    import statistics

    x, y = [list(s.values()) for s in series.values()]
    returns = [(x[i] / x[i - 1] + y[i] / y[i - 1]) / 2 - 1 for i in range(1, 81)]
    assert metrics["half_volatility"][0] == pytest.approx(
        statistics.stdev(returns) * 252**0.5
    )


def test_quarter_replay_compounds_with_correct_start_and_no_future_days():
    dates = [str(d.date()) for d in days]
    actual = lf.replay(dates, np.full(len(days), .001))
    assert actual["count"] == 70
    assert actual["median"] == pytest.approx(1.001**90 - 1)
    sample = np.zeros(len(days))
    sample[0] = -.80  # move into the first close is outside the first replay
    sample[-1] = -.25
    result = lf.replay(dates, sample)
    assert result["worst"]["end"] == dates[-1]
    assert result["worst"]["change"] == pytest.approx(-.25)
    assert lf.replay(dates[:119], sample[:119]) == {"count": 29}


def test_quarter_replay_excludes_large_start_gaps():
    dates = [str(d.date()) for d in days]
    selected = dates[:1] + dates[10:]
    assert lf.replay(selected, np.zeros(len(selected)))["count"] == 66


def test_chat_snapshot_bound_to_weights_and_time(source):
    import portfolio_chat

    weights = {"A": 1.0}
    report = run(weights)
    assert report["individual"]["A"]["recent_index"][0] == 100
    summary = portfolio_chat.snapshot(weights)
    assert summary["replay"]["count"] == 69
    assert summary["metrics"]["diversification_score"] == 0
    assert portfolio_chat.snapshot({"B": 1.0}) is None
    report["as_of"] = str((today - timedelta(days=6)).date())
    lf.store.archive("live_features", {lf.portfolio_key([weights]): report})
    assert portfolio_chat.snapshot(weights) is None
