"""Engineering invariants for the batched response and price recursion."""
from dataclasses import replace

import numpy as np
import pytest

from rf.validation import config, ecm, inference, lab, scenarios


@pytest.mark.parametrize("q,r", [(0, 1), (1, 2), (2, 8), (8, 8)])
@pytest.mark.parametrize("cuts", [None, 105, (70, 160)])
def test_exact_batched_gradient(q, r, cuts):
    m = lab.economy(17)["petrol"]
    f = ecm.fit_ecm(m.price, m.refined, q=q, r=r, cut=cuts, bg=False)
    for h, tau, params in [(1, 0., f.params), (8, .13, f.params),
                           (8, 1e-13, f.params*1e-12), (8, 0., f.params*0),
                           (12, 5., 7*f.params), (52, -1.5, f.params)]:
        g = replace(f, tau=tau, params=params)
        original = ecm.area_delta_reference(g, h, 10.)
        batched = ecm.area_delta(g, h, 10.)
        for k in original:
            np.testing.assert_array_equal(original[k], batched[k])


@pytest.mark.parametrize("q,r", [(0, 1), (2, 1), (8, 8)])
@pytest.mark.parametrize("start", [1, 4, 12])
def test_recursive_history(q, r, start):
    rng = np.random.default_rng(28)
    for lr in (ecm.LongRun(10., .87), ecm.LongRun(8., 1., 3., .2, 35),
               ecm.LongRun(11., .9, 2., .1, 40, 80, -4., -.11)):
        params = rng.normal(size=len(ecm.names(q, r, len(lr.cuts))))*.02
        params[-2:] = [-.2, -.11]
        for scale in (1.e-10, 1., 1.e7):
            args = (params, q, r, lr, scale*rng.normal(size=120).cumsum(),
                    rng.normal(size=120), rng.normal(size=start), start, .12)
            np.testing.assert_array_equal(ecm.recurse(*args), ecm.recurse_reference(*args))


def test_block_order_and_random_stream():
    for length in (1, 5, 11, 53):
        pool = np.arange(53, dtype=float)
        ref, fast = np.random.default_rng(123), np.random.default_rng(123)
        starts = ref.integers(0, len(pool)-length+1, size=int(np.ceil(53/length)))
        expected = np.concatenate([pool[i:i+length] for i in starts])[:53]
        np.testing.assert_array_equal(ecm._blocks(pool, 53, length, fast), expected)
        assert ref.random() == fast.random()


@pytest.mark.parametrize("stage", ["onestep", "differences"])
def test_unchanged_bootstrap_records(monkeypatch, stage):
    m = lab.economy(31, structure=scenarios.Structure("step", (110,), (4.,)))["petrol"]
    cfg = config.load()
    cfg["national"]["first_stage"] = stage
    def run():
        output = inference.bootstrap(m.price, m.latent, cfg=cfg, draws=39, seed=571)
        output.pop("fit")
        return output
    actual = run()
    monkeypatch.setattr(ecm, "area_delta", ecm.area_delta_reference)
    monkeypatch.setattr(ecm, "recurse", ecm.recurse_reference)
    expected = run()
    np.testing.assert_equal(actual, expected)


@pytest.mark.parametrize("seed", [1, 4, 31, 151, 810])
@pytest.mark.parametrize("cuts", [None, 105, (80, 160)])
def test_hinge_search_against_grid(seed, cuts):
    m = lab.economy(seed, noise="combined")["petrol"]
    f = ecm.fit_ecm(m.price, m.refined, q=2, r=1, cut=cuts, bg=False)
    y, x, rows = ecm.design(m.price, m.refined, f.u, 2, 1, f.long_run.regime(240) if cuts else None)
    groups = np.searchsorted(f.long_run.cuts, rows-1, side="right")
    for u in (f.u[rows-1], f.u[rows-1].round(1)):
        samples = [u[groups == j] for j in range(len(f.long_run.cuts)+1)]
        for opts in ({}, dict(groups=samples, min_share=.2)):
            assert ecm.estimate_threshold(y, x, u, **opts) == ecm.threshold_reference(y, x, u, **opts)


def test_hinge_ill_conditioned_and_ambiguous_revert(monkeypatch):
    rng = np.random.default_rng(731)
    x = rng.normal(size=(200, 5))
    x[:, 0] = 1.
    y, u = rng.normal(size=(2, 200))
    calls = []
    ref = ecm.threshold_reference
    def counting(*args, **kwargs):
        calls.append(True)
        return ref(*args, **kwargs)
    monkeypatch.setattr(ecm, "threshold_reference", counting)
    for outcome, residual in ((x[:, 1], u), (y, u*1e-9), (y, u+1e7)):
        assert ecm.estimate_threshold(outcome, x, residual) == ref(outcome, x, residual)
    assert len(calls) == 3


def test_extreme_wald_tail_against_closed_form_and_normal_tail():
    from scipy.special import log_ndtr
    tail = inference._negative_log_tail
    # P(chi2_1>x) = 2 Phi(-sqrt(x)), and chi2_4 has Erlang shape two.
    for statistic in (0., 3.25, 100., 1e4, 1e8):
        assert tail(statistic, 1) == pytest.approx(-np.log(2.)-log_ndtr(-np.sqrt(statistic)))
        assert tail(statistic, 2) == pytest.approx(statistic/2)
        assert tail(statistic, 4) == pytest.approx(statistic/2 - np.log1p(statistic/2))
    assert tail(10001., 9) > tail(10000., 9) > tail(10000., 11)
    for bad in (np.inf, np.nan, -1.):
        with pytest.raises(ValueError):
            tail(bad, 2)
