"""Small generative regressions independent of the model-fitting code."""

import math
import statistics
import numpy as np
from hypothesis import given, settings, strategies as st
from quant import diagnostics
from knowledge import common


@settings(max_examples=30, deadline=None, derandomize=True)
@given(seed=st.integers(0, 2**32 - 1), allocation=st.integers(0, 100))
def test_sample_volatility(seed, allocation):
    w = [allocation / 100, 1 - allocation / 100]
    r = np.random.default_rng(seed).uniform(-0.04, 0.04, (100, 2))
    result = diagnostics(w, r)
    expected = statistics.stdev(
        float(a * w[0] + b * w[1]) for a, b in r[: result["train"]]
    ) * math.sqrt(252)
    assert math.isclose(result["estimates"]["sample"], expected, rel_tol=1e-10)
    assert math.isclose(
        sum(result["contributions"]), result["volatility"], rel_tol=1e-10
    )
    assert result["es"] >= result["var"] - 1e-12
    assert -1 <= result["drawdown"] <= 0


@given(st.integers(0, 100), st.integers(0, 100))
def test_overlap_bound(a, b):
    x = {"A": a / 100, "B": 1 - a / 100}
    y = {"A": b / 100, "B": 1 - b / 100}
    assert math.isclose(common(x, y), 1 - abs(a - b) / 100, abs_tol=1e-12)
    assert common(x, y) == common(y, x)
