from demo_data import select_returns
from market_data import aligned_returns
import numpy as np
import pytest

def test_demo_reproducible():
    assert np.array_equal(select_returns(["SPY"]),select_returns(["SPY"]))
    assert select_returns(["SPY","GLD"]).shape==(504,2)

def test_missing_history():
    with pytest.raises(ValueError): aligned_returns({"SPY":{}})
