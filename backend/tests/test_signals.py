from datetime import date, timedelta
import numpy as np
import pytest
import live_features as lf
import signals


def test_signals():
    today = date(2025, 1, 1)
    rng = np.random.default_rng(888)
    r = rng.normal(0.001, 0.01, (160, 2))
    days = [str(today - timedelta(days=i)) for i in range(161, 0, -1)]
    series = {
        k: dict(zip(days, np.r_[1, np.cumprod(1 + r[:, i])]))
        for i, k in enumerate("AB")
    }
    reg = {k: dict(kind="equity", sector=k) for k in "AB"}
    report = lf.compute(series, {"A": 1}, {"A": 0.5, "B": 0.5}, reg, today)
    m = report["metrics"]
    a = r[:, 0]
    assert m["var_95"] == pytest.approx(-sorted(a)[7])
    assert m["sharpe_zero"] == pytest.approx(a.mean() / a.std(ddof=1) * 252**0.5)
    assert m["sortino_zero"] == pytest.approx(
        a.mean() / np.sqrt(np.mean(np.minimum(a, 0) ** 2)) * 252**0.5
    )
    assert m["covariance"][0][0] == pytest.approx(m["volatility"] ** 2)
    assert report["comparison"]["stress_replay"]["after"] == pytest.approx(
        r[a.argmin()].mean()
    )
    assert report["comparison"]["exposures"]["sector"]["A"] == -0.5
    assert report["sentiment_groups"]["crypto"]["score"] is None
    assert m["returns"]["252"] is None
    assert (
        signals.regime(a[:100], days[1:101])["latest"]
        == signals.regime(a, days[1:])["history"][20]
    )
    assert m["rolling_60"][0]["mean_pair_correlation"] is None
