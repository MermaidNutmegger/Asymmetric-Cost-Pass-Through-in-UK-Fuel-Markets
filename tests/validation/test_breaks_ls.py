import numpy as np
import pandas as pd
import pytest

from rf.breaks import fit_shift
from rf.validation import breaks_ls


def series(n=600, shifts=((300, 3.0),), seed=0, noise=1.0):
    rng = np.random.default_rng(seed)
    cost = np.cumsum(rng.normal(size=n)) + 50
    level = sum(size * (np.arange(n) >= k) for k, size in shifts)
    price = 10 + 0.9 * cost + level + rng.normal(scale=noise, size=n)
    idx = pd.date_range("2006-06-26", periods=n, freq="W-MON")
    return pd.Series(price, idx, name="p"), pd.Series(cost, idx, name="c")


def test_cut_range_matches_official_search():
    n = 1068
    assert list(breaks_ls.cuts(n)) == list(range(int(0.15 * n), int(0.85 * n) + 1))


@pytest.mark.parametrize("model", ["C", "C/S"])
def test_residuals_match_official_regression(model):
    price, cost = series()
    _, ours, _ = breaks_ls.fit(price.to_numpy(), cost.to_numpy(), [250], model)
    _, theirs = fit_shift(price.to_numpy(), cost.to_numpy(), 250, model)
    np.testing.assert_allclose(ours, theirs, atol=1e-9)


def test_profile_ssr_equals_brute_force():
    price, cost = series(n=200)
    prof = breaks_ls.profile(price, cost)
    k = int(prof.cut.iloc[17])
    x = np.column_stack([np.ones(200), cost, (np.arange(200) >= k).astype(float)])
    beta = np.linalg.lstsq(x, price.to_numpy(), rcond=None)[0]
    brute = float(((price.to_numpy() - x @ beta) ** 2).sum())
    assert prof.ssr.iloc[17] == pytest.approx(brute, rel=1e-12)


@pytest.mark.parametrize("seed", range(5))
def test_known_break_recovered(seed):
    price, cost = series(seed=seed)
    est = breaks_ls.estimate(price, cost)
    assert abs(est["cut"] - 300) <= 3


def test_ties_go_to_earliest_cut(monkeypatch):
    # Force an exactly flat SSR profile; the earliest admissible cut must win.
    price, cost = series(n=100)
    monkeypatch.setattr(breaks_ls, "fit", lambda y, x, shifts, model="C": (None, np.zeros(len(y)), 1.0))
    assert breaks_ls.estimate(price, cost)["cut"] == breaks_ls.cuts(100)[0]


def test_second_break_prefers_two_only_when_present():
    one = breaks_ls.second_break(*series(seed=1), first_cut=300)
    two_p, two_c = series(seed=1, shifts=((200, 3.0), (420, -4.0)))
    first = breaks_ls.estimate(two_p, two_c)["cut"]
    two = breaks_ls.second_break(two_p, two_c, first_cut=first)
    assert not one["prefers_two"]
    assert two["prefers_two"]
    found = sorted([first, two["second_cut"]])
    assert abs(found[0] - 200) <= 5 and abs(found[1] - 420) <= 5


def test_inputs_are_validated():
    price, cost = series(n=100)
    with pytest.raises(ValueError):
        breaks_ls.profile(price, cost.iloc[:-1])
    with pytest.raises(ValueError):
        breaks_ls.second_break(price, cost, first_cut=2)


def ar1_series(n=300, rho=0.9, shifts=((150, 3.0),), seed=0):
    rng = np.random.default_rng(seed)
    cost = np.cumsum(rng.normal(size=n)) + 50
    e = np.zeros(n)
    for t in range(1, n):
        e[t] = rho * e[t - 1] + rng.normal()
    level = sum(size * (np.arange(n) >= k) for k, size in shifts)
    idx = pd.date_range("2006-06-26", periods=n, freq="W-MON")
    return pd.Series(10 + 0.9 * cost + level + e, idx), pd.Series(cost, idx)


def test_raw_bic_over_selects_with_persistent_errors_but_calibration_does_not():
    # One true break, strongly persistent errors: raw BIC usually prefers two breaks,
    # while the calibrated share is not systematically small.
    raw, shares = [], []
    for seed in range(6):
        price, cost = ar1_series(seed=seed)
        out = breaks_ls.second_break_calibrated(price, cost, draws=19, seed=seed)
        raw.append(out["prefers_two"])
        shares.append(out["share_null_at_least_observed"])
    assert np.mean(raw) >= 0.5
    assert np.median(shares) > 0.1


@pytest.mark.parametrize("seed", range(3))
def test_calibration_detects_a_large_second_break(seed):
    # Checked across eight seeds before fixing this configuration: all at or below 0.026.
    price, cost = ar1_series(n=400, shifts=((130, 8.0), (280, -20.0)), seed=seed)
    out = breaks_ls.second_break_calibrated(price, cost, draws=39, seed=1)
    assert out["share_null_at_least_observed"] <= 0.05
