import numpy as np
import pandas as pd
import pytest

from rf.groundwork import equilibrium, roots


def test_signed_residual_and_sample():
    # Fixed simulation seed follows the draft protocol. Project the noise off
    # the intercept and cost so the exact test slope and residual are known.
    rng = np.random.default_rng(20261212)
    cost = pd.Series(rng.normal(size=250).cumsum(), name="cost")
    centred = cost - cost.mean()
    noise = rng.normal(size=len(cost))
    error = noise - noise.mean() - centred * (centred @ noise) / (centred @ centred)
    price = (3 + 2 * cost + error).rename("price")
    stats, residual = equilibrium(price, cost)
    assert stats["alpha"] == pytest.approx(3)
    assert stats["slope"] == pytest.approx(2)
    np.testing.assert_allclose(residual, error, atol=1e-10)
    assert stats["critical_5pct"] < -3  # cointegration critical value with one regressor
    with pytest.raises(ValueError):
        equilibrium(price.iloc[1:], cost)


def test_interpolation_bounds_are_reported():
    from statsmodels.tools.sm_exceptions import InterpolationWarning

    rng = np.random.default_rng(20261212)
    series = pd.Series(np.arange(300) + rng.normal(size=300), name="fixture")
    with pytest.warns(InterpolationWarning, match="outside"):
        result = roots(series)
    assert [r["n_input"] for r in result] == [300, 300, 299]
    assert result[0]["kpss_p"] == "<=0.01"
    assert result[-1]["kpss_p"] == ">=0.10"
