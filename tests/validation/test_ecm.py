import numpy as np
import pytest
import statsmodels.api as sm

from rf.validation import ecm

ASYM = {"const": 0.0, "dcp_0": 0.5, "dcp_1": 0.2, "dcn_0": 0.2, "dcn_1": 0.1, "dp_1": 0.2,
        "u_pos": -0.1, "u_neg": -0.3}
SYM = {"const": 0.0, "dcp_0": 0.35, "dcp_1": 0.15, "dcn_0": 0.35, "dcn_1": 0.15, "dp_1": 0.2,
       "u_pos": -0.2, "u_neg": -0.2}
STABLE = ecm.LongRun(a=5.0, b=0.9)


def test_responses_match_hand_calculation():
    # q = 0, r = 0, b = 1. Rise: impact 0.6 x 10 = 6, then price below equilibrium so th- = -0.3:
    # 6 + (-0.3)(6 - 10) = 7.2, then 7.2 + (-0.3)(7.2 - 10) = 8.04.
    # Fall: impact -0.3 x 10 = -3, price above equilibrium so th+ = -0.1:
    # -3 + (-0.1)(-3 + 10) = -3.7, then -3.7 + (-0.1)(-3.7 + 10) = -4.33.
    coef = {"const": 0.0, "dcp_0": 0.6, "dcn_0": 0.3, "u_pos": -0.1, "u_neg": -0.3}
    paths = ecm.response_paths(coef, q=0, r=0, slope=1.0, horizon=3, shock=10.0)
    np.testing.assert_allclose(paths.rise, [6.0, 7.2, 8.04])
    np.testing.assert_allclose(paths.fall, [-3.0, -3.7, -4.33])
    assert ecm.area(coef, 0, 0, 1.0, 3, 10.0) == pytest.approx(3.0 + 3.5 + 3.71)


def test_symmetric_parameters_give_zero_area_and_mirror_paths():
    paths = ecm.response_paths(SYM, 1, 1, 0.9, 8, 10.0)
    np.testing.assert_allclose(paths.fall, -paths.rise, atol=1e-12)
    assert ecm.area(SYM, 1, 1, 0.9, 8, 10.0) == pytest.approx(0.0, abs=1e-12)


def test_intercept_drift_is_not_counted_as_a_response():
    drift = dict(SYM, const=0.4)
    assert ecm.area(drift, 1, 1, 0.9, 8, 10.0) == pytest.approx(0.0, abs=1e-9)


def test_design_rows_equal_recursion_rows_and_never_look_ahead():
    price, cost = ecm.simulate(300, lr=STABLE, coef=ASYM, q=1, r=1, seed=3)
    p, c = price.to_numpy(), cost.to_numpy()
    u = p - STABLE.equilibrium(c, np.zeros(300))
    y, x, rows = ecm.design(p, c, u, 1, 1)
    params = np.array([ASYM[k] for k in ecm.names(1, 1, False)])
    # Regenerating with the true shocks must reproduce the observed prices exactly.
    eps = np.zeros(300)
    eps[rows] = y - x @ params
    again = ecm.recurse(params, 1, 1, STABLE, c, eps, p, start=int(rows[0]))
    np.testing.assert_allclose(again, p, atol=1e-9)
    # Changing anything after row t leaves row t of the design unchanged.
    t = 150
    p2, c2 = p.copy(), c.copy()
    p2[t + 1:] += 50
    c2[t + 1:] -= 50
    _, x2, _ = ecm.design(p2, c2, p2 - STABLE.equilibrium(c2, np.zeros(300)), 1, 1)
    i = int(np.where(rows == t)[0][0])
    np.testing.assert_array_equal(x[i], x2[i])


def test_estimator_recovers_parameters_given_the_true_equilibrium_error():
    # Isolates the second stage: with the true u, the estimator is unbiased.
    est = []
    for seed in range(10):
        price, cost = ecm.simulate(1100, lr=STABLE, coef=ASYM, q=1, r=1, seed=seed)
        p, c = price.to_numpy(), cost.to_numpy()
        y, x, _ = ecm.design(p, c, p - STABLE.equilibrium(c, np.zeros(1100)), 1, 1)
        est.append(sm.OLS(y, x).fit().params)
    mean = dict(zip(ecm.names(1, 1, False), np.mean(est, axis=0)))
    # Tolerances are about 3 Monte Carlo standard errors of the 10-run mean.
    assert mean["dcp_0"] == pytest.approx(0.5, abs=0.02)
    assert mean["dcn_0"] == pytest.approx(0.2, abs=0.03)
    assert mean["u_pos"] == pytest.approx(-0.1, abs=0.015)
    assert mean["u_neg"] == pytest.approx(-0.3, abs=0.07)


def test_zero_split_is_unbiased_under_symmetry():
    est = []
    for seed in range(10):
        price, cost = ecm.simulate(1100, lr=STABLE, coef=SYM, q=1, r=1, seed=seed)
        fit = ecm.fit_ecm(price, cost, cut=None, q=1, r=1, bg=False, first_stage="static")
        est.append([fit.coef()["u_pos"], fit.coef()["u_neg"]])
    pos, neg = np.mean(est, axis=0)
    assert pos == pytest.approx(-0.2, abs=0.03) and neg == pytest.approx(-0.2, abs=0.03)


def test_zero_split_attenuates_the_fast_side_and_threshold_reduces_it():
    # Documents finding A6: asymmetric adjustment shifts the mean of the true error into
    # the first-stage intercept, so splitting the OLS residual at zero misclassifies weeks.
    zero, est = [], []
    for seed in range(10):
        price, cost = ecm.simulate(1100, lr=STABLE, coef=ASYM, q=1, r=1, seed=seed)
        zero.append(ecm.fit_ecm(price, cost, cut=None, q=1, r=1, bg=False, first_stage="static").coef()["u_neg"])
        est.append(ecm.fit_ecm(price, cost, cut=None, q=1, r=1, bg=False, first_stage="static",
                               threshold="estimate").coef()["u_neg"])
    assert np.mean(zero) > -0.2            # truth is -0.3
    assert np.mean(est) < np.mean(zero)    # the estimated split moves towards the truth


def test_wald_tests_have_roughly_nominal_size_under_symmetry():
    rejections = {"H2": 0, "H3": 0}
    sims = 120
    for seed in range(sims):
        price, cost = ecm.simulate(600, lr=STABLE, coef=SYM, q=1, r=1, seed=1000 + seed)
        table = ecm.fit_ecm(price, cost, cut=None, q=1, r=1, bg=False, first_stage="static").tests().set_index("test")
        for h in rejections:
            rejections[h] += table.loc[h, "p"] < 0.05
    for h, count in rejections.items():
        assert 0.01 <= count / sims <= 0.12, (h, count / sims)


def test_breusch_godfrey_steps_up_when_dynamics_are_missing():
    coef = dict(SYM)
    coef.pop("dp_1")
    coef.update({"dp_1": 0.35, "dp_2": 0.3})
    price, cost = ecm.simulate(1100, lr=STABLE, coef=coef, q=1, r=2, seed=7)
    fit = ecm.fit_ecm(price, cost, cut=None, q=1, r=1, bg=True)
    assert fit.bg_path[0]["r"] == 1 and min(fit.bg_path[0]["bg_p_4"], fit.bg_path[0]["bg_p_12"]) < 0.05
    assert fit.r >= 2 and fit.complete


def test_break_is_dated_and_pulse_included():
    lr = ecm.LongRun(a=5.0, b=0.9, delta=4.0, cut=600)
    price, cost = ecm.simulate(1100, lr=lr, coef=dict(ASYM, pulse=0.0), q=1, r=1, seed=11)
    fit = ecm.fit_ecm(price, cost, cut="estimate", q=1, r=1, bg=False, first_stage="static")
    assert abs(fit.long_run.cut - 600) <= 15 and "pulse" in fit.names


def test_overlap_rule_flags_one_sided_errors():
    price, cost = ecm.simulate(600, lr=STABLE, coef=SYM, q=1, r=1, seed=5)
    fit = ecm.fit_ecm(price, cost, cut=None, q=1, r=1, bg=False, first_stage="static")
    assert ecm.overlap(fit)["available"]
    fit.u = np.abs(fit.u) + 1.0
    assert not ecm.overlap(fit)["available"]


def test_vectorised_design_equals_row_by_row_reference():
    rng = np.random.default_rng(4)
    n = 120
    p, c = np.cumsum(rng.normal(size=n)), np.cumsum(rng.normal(size=n))
    u = rng.normal(size=n)
    d = (np.arange(n) >= 60).astype(float)
    for q, r, tau, dd in ((0, 1, 0.0, None), (2, 3, 0.4, d), (8, 8, -0.2, d)):
        y, x, rows = ecm.design(p, c, u, q, r, dd, tau=tau)
        dp, dc = np.r_[0, np.diff(p)], np.r_[0, np.diff(c)]
        ddiff = None if dd is None else np.r_[0, np.diff(dd)]
        ref = np.vstack([ecm._row(t, dp, dc, ddiff, u[t - 1], q, r, dd is not None, tau) for t in rows])
        np.testing.assert_array_equal(x, ref)
        np.testing.assert_array_equal(y, dp[rows])


def test_delta_method_gradient_and_standard_error():
    # A_H is linear in the impact coefficients when the error term is switched off,
    # so its derivative with respect to dcp_0 is exactly the shock.
    price, cost = ecm.simulate(800, lr=STABLE, coef=ASYM, q=1, r=1, seed=21)
    fit = ecm.fit_ecm(price, cost, cut=None, q=1, r=1, bg=False, first_stage="static")
    out = ecm.area_delta(fit, 8, 10.0)
    assert out["area"] == pytest.approx(ecm.fit_area(fit, 8, 10.0))
    assert out["se"] > 0 and np.isfinite(out["z"])
    flat = dict(fit.coef(), u_pos=0.0, u_neg=0.0, dp_1=0.0)
    h = 1e-6
    up, down = dict(flat, dcp_0=flat["dcp_0"] + h), dict(flat, dcp_0=flat["dcp_0"] - h)
    slope = fit.long_run.slope_post
    deriv = (ecm.area(up, 1, 1, slope, 8, 10.0) - ecm.area(down, 1, 1, slope, 8, 10.0)) / (2 * h)
    assert deriv == pytest.approx(8 * 10.0, rel=1e-6)   # 10p impact carried through 8 weeks


def test_onestep_first_stage_recovers_long_run_relation():
    price, cost = ecm.simulate(1100, lr=STABLE, coef=ASYM, q=1, r=1, seed=31)
    a, slope, delta, lam, u = ecm.long_run_onestep(price, cost, None, 4, 4)
    assert slope == pytest.approx(0.9, abs=0.03) and delta == 0.0 and lam == 0.0
    lr = ecm.LongRun(a=5.0, b=0.9, delta=6.0, cut=550)
    price, cost = ecm.simulate(1100, lr=lr, coef=dict(SYM, pulse=0.0), q=1, r=1, seed=32)
    a, slope, delta, lam, u = ecm.long_run_onestep(price, cost, lr.regime(1100), 4, 4)
    assert slope == pytest.approx(0.9, abs=0.03) and delta == pytest.approx(6.0, abs=1.0)


def test_onestep_refuses_a_relation_without_equilibrium_correction():
    n = 300
    cost = np.linspace(10, 40, n) + np.sin(np.arange(n))
    price = 10 * 1.02 ** np.arange(n)            # explosive: no correction towards cost
    with pytest.raises(ValueError):
        ecm.long_run_onestep(price, cost, None, 1, 1)
