from datetime import date, timedelta

import pytest

from stress_analogues import stress_analogues
from stress_context import build_stress_context


def test_flat_history():
    result = stress_analogues([100.0] * 1000)
    assert result["status"] == "descriptive_only"
    assert result["mean_pct"] == 0
    indices = [m["index"] for m in result["matches"]]
    assert all(a - b > 5 for a, b in zip(indices, indices[1:]))
    assert max(indices) + 5 < 999


def test_short_history():
    assert stress_analogues([100.0] * 273)["status"] == "insufficient_sample"


def test_context_dates():
    rows = [
        {"date": (date(2020, 1, 1) + timedelta(days=i)).isoformat(),
         "adjusted_close": 100}
        for i in range(300)
    ]
    result = build_stress_context("TEST", list(reversed(rows)))
    assert result["observations"] == 300
    assert result["first_date"] == "2020-01-01"
    assert result["market_sentiment"] is None
    assert set(result["historical_reactions"]) == {"5", "20", "60"}


def test_duplicate():
    row = {"date": "2020-01-01", "adjusted_close": 100}
    with pytest.raises(ValueError):
        build_stress_context("TEST", [row, row])


def test_future():
    row = {"date": (date.today() + timedelta(days=1)).isoformat(),
           "adjusted_close": 100}
    with pytest.raises(ValueError):
        build_stress_context("TEST", [row])
