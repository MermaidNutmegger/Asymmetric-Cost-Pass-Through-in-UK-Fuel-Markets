"""Compare optimisations with the original calculations on synthetic data."""
import json
import sqlite3
from contextlib import closing

import numpy as np
import pandas as pd
import pytest

from rf.provenance import REPO_ROOT
from rf.validation import breaks_ls as ls, config, ecm, inference, runner, scenarios
from rf.validation.search import Profiles


def pair(seed, n=151):
    rng = np.random.default_rng(seed)
    x = 50 + rng.normal(size=n).cumsum()
    y = 10 + .96*x + rng.normal(size=n) + 3*(np.arange(n) >= n//2)
    return pd.Series(y), pd.Series(x)


@pytest.mark.parametrize("model", ["C", "C/S"])
@pytest.mark.parametrize("seed", [0, 1, 123])
def test_every_admissible_score_and_selected_fit(model, seed):
    p, c = pair(seed)
    n = len(p)
    profiles = Profiles(p.to_numpy(), c.to_numpy(), model)
    grid = np.array(ls.cuts(n))
    np.testing.assert_allclose(profiles.scores(grid)[0], ls.profile(p, c, model).ssr,
                               rtol=1e-10, atol=1e-9)
    first = ls.select_cut(p, c, model)
    assert first == ls.estimate(p, c, model)["cut"]
    h = int(np.ceil(.15*n))
    other = np.arange(h, n-h+1)
    other = other[np.abs(other-first) >= h]
    expected = [ls.fit(p.to_numpy(), c.to_numpy(), sorted([first, k]), model)[2] for k in other]
    np.testing.assert_allclose(profiles.scores(other, np.array([[first]]))[0], expected,
                               rtol=1e-10, atol=1e-9)
    assert ls.second_break(p, c, first, model, fast=True) == ls.second_break(p, c, first, model)


@pytest.mark.parametrize("model", ["C", "C/S"])
def test_batched_calibration_preserves_seed_and_summary(model):
    p, c = pair(913, 99)
    # Cross the batch boundary so that reseeding or dropping shocks is visible.
    args = dict(draws=35, seed=789, model=model)
    assert ls.second_break_calibrated(p, c, **args) == ls.second_break_calibrated(
        p, c, reference=True, **args)


def test_uncertain_breaks_revert_to_full_search(monkeypatch):
    p, c = pair(2)
    calls = []
    original = ls.estimate
    def record(*args):
        calls.append(True)
        return original(*args)
    monkeypatch.setattr(ls, "estimate", record)
    flat = 2*c + 1
    assert ls.select_cut(flat, c) == original(flat, c)["cut"]
    assert calls
    with pytest.raises(ValueError, match="Singular"):
        ls.select_cut(p, c*0 + 1)


@pytest.mark.parametrize("shifts", [(), (60,), (60, 145)])
def test_qr_uses_same_lag_order(shifts):
    for seed in range(4):
        p, c = pair(seed, 220)
        x, y = c.to_numpy(), p.to_numpy()
        d = np.column_stack([np.arange(len(p)) >= k for k in shifts]) if shifts else None
        if d is not None:
            d = d.astype(float)
        u = ls.fit(y, x, shifts)[1]
        for orders in [(2, 4), (5, 2), (8, 8)]:
            args = (y, x, u, d, *orders)
            assert ecm.select_lags(*args) == ecm.select_lags_reference(*args)


def test_full_nested_refits_equal_reference(monkeypatch):
    cfg = config.load()
    cfg["national"].update(q_max=2, r_max=2, break_rule="select", calibration_draws=3)
    _, x = pair(4, 160)
    p, _ = scenarios.generate(x.to_numpy(), np.random.default_rng(51).normal(0, .3, len(x)),
                              scenarios.Structure("step", (80,), (5.,)), "symmetric")
    def run():
        return inference.bootstrap(p, x.to_numpy(), cfg=cfg, seed=442, draws=4)
    fast = run()
    original = ls.second_break_calibrated
    monkeypatch.setattr(ls, "second_break_calibrated",
                        lambda *a, **kw: original(*a, reference=True, **kw))
    monkeypatch.setattr(ecm, "select_lags", ecm.select_lags_reference)
    reference = run()
    assert reference["failures"] == fast["failures"] == 0
    assert reference["selection"] == fast["selection"]
    assert reference["point"] == fast["point"]
    np.testing.assert_array_equal(reference["values"], fast["values"])


def demo():
    return json.loads((REPO_ROOT / "config/validation-demo.json").read_text())


def contents(folder):
    with closing(sqlite3.connect(folder / "results.sqlite")) as db:
        return list(runner.records(db))


def test_resume_parallel_and_interrupt(tmp_path, monkeypatch):
    folder = tmp_path / "parallel"
    prepared = runner.prepare(demo())
    save = runner._save
    def request_pause(db, key, body):
        save(db, key, body)
        (folder / "pause").touch()
    monkeypatch.setattr(runner, "_save", request_pause)
    runner.run(folder, prepared, workers=2)
    state = runner.status(folder)
    assert state["pause_requested"] and state["saved"] == 2
    monkeypatch.setattr(runner, "_save", save)
    runner.run(folder, prepared, workers=1)
    assert runner.status(folder)["saved"] == 4
    assert runner.status(folder)["sample_errors"] == 0
    runner.run(folder, prepared)
    # Compare to uninterrupted sequential evaluation without reading any checkpoint.
    spec, cells, costs = prepared
    expected = []
    for sample in range(4):
        body = runner._compute(0, sample, costs["gasoline"], cells[0],
                               spec["settings"], spec["plan"], 7021)
        expected.append(json.loads(runner.zlib.decompress(body)))
    assert contents(folder) == expected
    changed = demo()
    changed["draws"] += 1
    with pytest.raises(ValueError, match="different"):
        runner.run(folder, runner.prepare(changed))
    with closing(sqlite3.connect(folder / "results.sqlite")) as db:
        with db:
            db.execute("UPDATE results SET digest='invalid' WHERE sample=0")
    with pytest.raises(ValueError, match="Corrupted"):
        runner.run(folder, prepared)


def test_demo_limits_and_lease(tmp_path):
    with pytest.raises(ValueError, match="budget"):
        runner.prepare(dict(demo(), draws=11))
    with runner._lease(tmp_path):
        with pytest.raises(RuntimeError, match="lease"):
            with runner._lease(tmp_path):
                pytest.fail("Concurrent writer")


def test_qr_singular_design_falls_back(monkeypatch):
    p, c = pair(8)
    calls = []
    original = ecm.select_lags_reference
    def record(*args):
        calls.append(True)
        return original(*args)
    monkeypatch.setattr(ecm, "select_lags_reference", record)
    args = (p.to_numpy(), c.to_numpy(), np.zeros(len(p)), None, 3, 3)
    from statsmodels.tools.sm_exceptions import SingularMatrixWarning
    with pytest.warns(SingularMatrixWarning):
        assert ecm.select_lags(*args) == original(*args)
    assert calls


def test_floor_boundary_and_no_legal_split():
    p, c = pair(302, 103)
    k = next(iter(ls.cuts(len(p))))
    assert ls.second_break(p, c, k, fast=True) == ls.second_break(p, c, k)
    with pytest.raises(ValueError, match="No admissible"):
        ls.second_break(p, c, 51, trim=.4, fast=True)


def test_no_hidden_fields_or_mismatched_correlations():
    plan = demo()
    with pytest.raises(ValueError, match="Unexpected"):
        runner.prepare(dict(plan, seed=123))
    plan["cells"].append(dict(plan["cells"][0], fuel="diesel", rho=.8, benchmark="ulsd"))
    with pytest.raises(ValueError, match="correlation"):
        runner.prepare(plan)


def test_checkpoint_budget_and_idempotent_resume(tmp_path):
    prepared = runner.prepare(demo())
    runner.run(tmp_path, prepared, budget=1)
    first = contents(tmp_path)
    assert len(first) == 1
    runner.run(tmp_path, prepared, minutes=1e-12)
    assert contents(tmp_path) == first
    prepared[0]["costs"]["gasoline"] = "revised"
    with pytest.raises(ValueError, match="different"):
        runner.run(tmp_path, prepared)


@pytest.mark.parametrize("field,bad", [("number", True), ("number", 1.2), ("noise_sd", np.nan),
                                       ("theta", -np.inf), ("fuel", "unknown"), ("rho", False)])
def test_invalid_plan_rejected_before_market_access(monkeypatch, field, bad):
    monkeypatch.setattr(scenarios, "market_costs", lambda: pytest.fail("market accessed"))
    plan = dict(demo(), stage="screen", samples=200, draws=199)
    plan["cells"][0][field] = bad
    with pytest.raises(ValueError):
        runner.prepare(plan)


def test_prepared_identity_check_precedes_database(tmp_path):
    folder = tmp_path / "should-stay-absent"
    ident, cells, costs = runner.prepare(demo())
    with pytest.raises(ValueError):
        costs["gasoline"][0] += 1.
    ident["settings"]["national"]["q_max"] = 3
    with pytest.raises(ValueError, match="different"):
        runner.run(folder, (ident, cells, costs))
    assert not folder.exists()
