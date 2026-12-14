import pytest
from market_stress import price_stress


def test_insufficient():
    assert price_stress([100] * 272)["score"] is None


def test_flat():
    result = price_stress([100] * 273)
    assert result["score"] == 50
    assert result["reference_observations"] == 252


def test_shock():
    result = price_stress([100] * 272 + [70])
    assert result["score"] == 100


def test_scale_invariance():
    prices = [100] * 272 + [70]
    assert price_stress(prices) == price_stress([p * 10 for p in prices])


@pytest.mark.parametrize("bad", [0, -1, float("nan"), float("inf")])
def test_invalid(bad):
    with pytest.raises(ValueError):
        price_stress([100] * 272 + [bad])
