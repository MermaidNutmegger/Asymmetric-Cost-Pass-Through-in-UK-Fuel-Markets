import numpy as np
import pytest

from rf.unit_audit import counts
from rf.validation import audit, config, ecm, inference, scenarios


def fixture():
    cfg = config.load()
    cfg["national"].update(q_max=2, r_max=2, break_rule="stable")
    rng = np.random.default_rng(314)
    x = 50 + rng.normal(size=230).cumsum()
    eps = rng.normal(0, .25, len(x))
    p, _ = scenarios.generate(x, eps, scenarios.Structure("stable", slope=.87), "up")
    return cfg, p, x


def test_settings_determine_estimator_and_interval():
    cfg, p, x = fixture()
    actual = ecm.fit_ecm(p, x, cfg=cfg)
    expected = ecm.long_run_onestep(p, x, None, 2, 2)
    assert actual.long_run.b == pytest.approx(expected[1])
    cfg["national"]["first_stage"] = "static"
    assert abs(ecm.fit_ecm(p, x, cfg=cfg).long_run.b - expected[1]) > 1e-5
    cfg["national"]["first_stage"] = "unit"
    assert ecm.fit_ecm(p, x, cfg=cfg).long_run.b == 1.
    cfg["national"]["interval"] = "basic"
    basic = inference.bootstrap(p, x, cfg=cfg, draws=39, seed=12)
    cfg["national"]["interval"] = "percentile"
    pct = inference.bootstrap(p, x, cfg=cfg, draws=39, seed=12)
    np.testing.assert_equal(basic["values"], pct["values"])
    assert list(basic["intervals"]) == ["basic"]
    assert basic["intervals"]["basic"]["ci95"] != pct["intervals"]["percentile"]["ci95"]


@pytest.mark.parametrize("label", ["H1", "H2", "H3"])
def test_only_own_restriction(label):
    cfg, p, x = fixture()
    fit = ecm.fit_ecm(p, x, cfg=cfg, q=2, r=1)
    gen = inference.restrict(fit, p, x, label)
    np.testing.assert_allclose(fit.restriction(label) @ gen.params, 0, atol=1e-10)
    if label != "H1":
        assert np.linalg.norm(fit.restriction("H1") @ gen.params) > .001
    if label != "H3":
        assert np.linalg.norm(fit.restriction("H3") @ gen.params) > .001
    result = inference.bootstrap(p, x, cfg=cfg, hypothesis=label, draws=39)
    assert 0 < result["p_boot"] <= 1


def test_every_draw_repeats_selection(monkeypatch):
    cfg, p, x = fixture()
    cfg["national"].update(break_rule="select", calibration_draws=2, threshold="estimate")
    calls = []
    for module, name in [(ecm, "select_lags"), (ecm, "acorr_breusch_godfrey"),
                         (ecm.breaks_ls, "second_break_calibrated"), (ecm, "estimate_threshold")]:
        original = getattr(module, name)

        def count(*args, original=original, name=name, **kwargs):
            calls.append(name)
            return original(*args, **kwargs)
        monkeypatch.setattr(module, name, count)
    out = inference.bootstrap(p, x, cfg=cfg, draws=2)
    assert out["withheld"]
    assert calls.count("select_lags") == calls.count("second_break_calibrated") == 3
    assert calls.count("estimate_threshold") >= 3
    assert calls.count("acorr_breusch_godfrey") >= 6


@pytest.mark.parametrize("stage,model", [("static", "C"), ("onestep", "C"),
                                         ("unit", "C"), ("onestep", "C/S")])
def test_two_pulses_and_recursion(stage, model):
    cfg, _, x = fixture()
    cfg["national"].update(break_rule="two", first_stage=stage, model=model)
    p, _ = scenarios.generate(x, np.random.default_rng(13).normal(0, .1, len(x)),
                              scenarios.Structure("two", (65, 158), (6., -7.)), "symmetric")
    fit = ecm.fit_ecm(p, x, cfg=cfg)
    assert len(fit.long_run.cuts) == 2 and "pulse2" in fit.names
    eps = np.zeros_like(x)
    eps[fit.rows] = fit.resid
    replay = ecm.recurse(fit.params, fit.q, fit.r, fit.long_run, x, eps, p, fit.rows[0])
    np.testing.assert_allclose(replay, p, atol=1e-9)


def test_differences_has_no_equilibrium_test():
    cfg, p, x = fixture()
    cfg["national"]["first_stage"] = "differences"
    fit = ecm.fit_ecm(p, x, cfg=cfg)
    assert fit.q == fit.r == 8
    assert fit.tests().test.tolist() == ["H1", "H2"]
    with pytest.raises(ValueError):
        fit.restriction("H3")


@pytest.mark.parametrize("scale", [.3, .45])
@pytest.mark.parametrize("case", ["offset", "offset_large"])
def test_cancelling_paths_are_genuine_nulls(case, scale):
    params = scenarios.coefficients(case, scale=scale)
    path = ecm.response_paths(params, 2, 1, 1., 8, 10.)
    assert path.gap.min() < 0 < path.gap.max()
    assert abs(path.gap.sum()) < 1e-9


def test_shocks_directions_and_structures():
    _, _, x = fixture()
    eps, same = scenarios.shocks(len(x), 1., 112)
    np.testing.assert_equal(eps, same)
    for structure in [scenarios.Structure("ramp", (20, 80), (5.,)),
                      scenarios.Structure("step", (55,), (6.,)),
                      scenarios.Structure("slope", (60,), (.1,))]:
        for case in ["symmetric", "up", "short", "correction", "down"]:
            _, truth = scenarios.generate(x, eps, structure, case)
            if case == "symmetric":
                assert abs(truth) < 1e-9
            else:
                assert (truth < 0) == (case == "down")


def test_equivalence_ranks_and_multiplicity():
    vals = np.arange(-199, 200) / 100
    out = inference.intervals(0, 1, vals, np.ones(399), 4, "compare")
    for result in out.values():
        assert result["ci95"] == pytest.approx((-1.9, 1.9))
        assert result["equivalent"] and not result["rejects_zero"]
    wide = inference.intervals(0, 1, vals * 10, np.ones(399), 4, "basic")
    assert not wide["basic"]["equivalent"]
    assert inference.holm_slots([.03, None]) == [.06, None]


def test_validation_gates_and_commitment(tmp_path):
    private, public = tmp_path / "root", tmp_path / "commitment"
    audit.commit_seed(private, public)
    root = audit.verify_seed(private, public)
    with pytest.raises(FileExistsError):
        audit.commit_seed(private, public)
    screen, final = [audit.streams(root, k, 5, 1)[1] for k in ("screen", "final")]
    assert not np.array_equal(screen, final)
    np.testing.assert_equal(final, audit.streams(root, "final", 5, 1)[1])
    private.write_bytes(b"invalid")
    with pytest.raises(ValueError):
        audit.verify_seed(private, public)
    for stage, count, boundary in [("screen", 200, 21), ("final", 500, 36)]:
        assert audit.size_gate(boundary, count, stage)["passed"]
        assert not audit.size_gate(boundary + 1, count, stage)["passed"]
    bounds = [[-21, -19]] * 475 + [[-25, -23]] * 25
    result = audit.evaluate([-19] * 500, bounds, -20)
    assert result["passed"] and result["tolerance"] == 2 and result["wrong_sign"] == 0
    assert not audit.evaluate([2] * 500, [[-3, 3]] * 500, 0)["passed"]


def test_unit_candidates_are_only_counted():
    data = [1.47, .01, 147., 149., 0., np.nan]
    assert counts(data) == dict(positive=4, sub10=2, potential_pounds=1)
    assert data[0] == 1.47


def test_pairing_and_family_error():
    from rf.validation.experiment import Cell, family_error, repetition
    cfg, _, x = fixture()
    cell = Cell(4, "petrol", "gasoline", "offset", scenarios.Structure("stable"), .4, .3, -.15, .5)
    args = dict(root=7, stage="screen", sample=3, hypothesis="area", draws=2)
    one = repetition(x, cell, cfg, **args)
    two = repetition(x, cell, cfg, **args)
    np.testing.assert_equal(one["values"], two["values"])
    assert abs(one["area_truth"]) < 1e-9 and one["withheld"]
    with pytest.raises(ValueError, match="fixed"):
        repetition(x, cell, cfg, **dict(args, stage="final"))
    assert family_error([[.01, .04], [.01, .09]], (False, True)) == .5
    assert family_error([[.04, .04]], (True, True)) == 0


def test_calendar_builder_never_loads_a_retail_series(monkeypatch):
    import pandas as pd

    files = {"gasoline", "ulsd", "brent", "bank_holidays", "gov_holidays", "fx"}
    class Input:
        def read_text(self, encoding):
            return "example"
    def observe(key):
        files.remove(key)
        return Input()
    days = pd.date_range("2006-05-01", "2026-12-10")
    series = pd.Series(1., index=days)
    monkeypatch.setattr(scenarios, "raw_file", observe)
    monkeypatch.setattr(scenarios, "holidays", lambda *args: [])
    for func in ("read_eia", "read_brent", "read_fx"):
        monkeypatch.setattr(scenarios, func, lambda *args: series)
    assert scenarios.market_costs().shape == (1068, 3)
    assert not files


def test_missing_draws_withhold(monkeypatch):
    cfg, p, x = fixture()
    def fail(*args, **kwargs):
        raise ValueError("Rejected synthetic fit")
    monkeypatch.setattr(ecm, "recurse", fail)
    out = inference.bootstrap(p, x, cfg=cfg, draws=40)
    assert out["failures"] == 40 and out["withheld"] and "intervals" not in out


def test_threshold_and_95_percent_coverage_rules():
    _, p, x = fixture()
    cfg = config.load()
    cfg["national"].update(threshold="estimate", break_rule="stable", q_max=2, r_max=2)
    fit = ecm.fit_ecm(p, x, cfg=cfg)
    assert abs(fit.tau) > 1e-9
    assert audit.evaluate([0.] * 500, [[-1., 1.]] * 500, 0.)["passed"]
    assert not audit.evaluate([1.] * 500, [[0., 2.]] * 500, 1.)["passed"]
