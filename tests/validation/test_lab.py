import json
import zlib
from contextlib import closing
from itertools import product

import numpy as np
import pytest

from rf.validation import config, ecm, inference, lab, review, runner, scenarios


def row(values, sample=0, fuel="petrol"):
    return dict(cell=101, sample=sample, fuel=fuel, point=0., area_truth=0.,
                draws=399, failures=399-len(values), reasons={"failed": 399-len(values)},
                withheld=False, scale=1., scales=np.ones(len(values)), values=values)


@pytest.mark.parametrize("count,shift,flag,interval", [
    (9, 0, "rejects_zero", "interval_excludes_zero"),
    (19, -4, "equivalent", "interval_inside_margin")])
def test_interval_conflict(count, shift, flag, interval):
    values = np.r_[-np.ones(count), np.ones(398-count)] + shift
    d = review.decision(row(values), "percentile", config.load())
    assert d[interval] and not d[flag]
    assert max(d["p_zero"] if shift == 0 else 0, d["p_equiv"]) == pytest.approx(20/399)


def test_scale_failures_and_ties():
    r = row(np.zeros(399))
    r["scales"][:19] = 0
    d = review.decision(r, "studentised", config.load())
    assert d["p_zero"] == 1 and d["survivors"] == 380
    r["scales"][19] = 0
    assert review.decision(r, "studentised", config.load()) is None
    assert review.decision(r, "basic", config.load())["survivors"] == 399


def test_ledger_and_partial_family():
    cfg = config.load()
    cfg["validation"]["final_samples"] = 3
    rows = [row(np.ones(399), i, fuel) for i, fuel in product(range(3), review.FUELS)]
    for r in rows:
        if r["fuel"] == "diesel":
            r.update(area_truth=4., point=4., values=np.full(399, 4.))
    def check(data):
        return review.paired(data, 101, dict.fromkeys(review.FUELS, "percentile"),
                             dict(petrol=0., diesel=4.), cfg)
    result = check(rows[::-1])
    assert result["zero"]["rate"] == 1 and result["equiv"]["rate"] == 0
    for bad in (rows[:-1], rows+[rows[0]]):
        with pytest.raises(ValueError):
            check(bad)
    rows[0]["withheld"] = True
    assert not check(rows)["complete"]


def test_unknown_null_bounds_and_resolution():
    keys = review.SECONDARY
    assert len(keys) == 14
    p = dict.fromkeys(keys, None)
    truth = dict.fromkeys(keys, True)
    p[keys[6]] = 2/400
    assert not review.family(p, truth, keys)["possible_error"]
    p[keys[6]] = 2/800
    truth[keys[6]] = None
    event = review.family(p, truth, keys)
    assert event["possible_error"] and not event["known_error"]
    assert event["unavailable"] == 13


def test_rank_requires_complete_comparison_and_defers_fallback():
    cells = {i: dict(passed=True, bias=0., width=1., raw=dict(rate=.05)) for i in range(101, 107)}
    candidates = {k: cells for k in product(("unit", "static", "onestep", "differences"),
                                             ("studentised", "percentile", "basic"))}
    assert review.rank(candidates, "petrol")[0] == ("onestep", "basic")
    assert review.rank(candidates, "petrol")[-3][0] == "differences"
    candidates.pop(("static", "basic"))
    with pytest.raises(ValueError):
        review.rank(candidates, "petrol")


def test_shared_history_and_null_labels():
    kwargs = dict(cases=("equal_sum", "correction"), noise="combined")
    a = lab.economy(91, proxy="refined_exact", **kwargs)
    b = lab.economy(91, proxy="one_sided", **kwargs)
    np.testing.assert_array_equal(a["petrol"].brent, a["diesel"].brent)
    for f in a:
        np.testing.assert_array_equal(a[f].price, b[f].price)
        assert lab.true_null(b[f], "refined", "H1") is None
        assert lab.true_null(a[f], "brent", "H1") is None
    assert not lab.true_null(a["petrol"], "refined", "H1")
    assert lab.true_null(a["petrol"], "refined", "H2")
    assert lab.true_null(a["diesel"], "refined", "H1")
    assert not lab.true_null(a["diesel"], "refined", "H3")
    c = scenarios.coefficients("equal_sum")
    assert c["dcp_0"] != c["dcn_0"]
    assert sum(c[f"dcp_{i}"]-c[f"dcn_{i}"] for i in range(3)) == pytest.approx(0.)


def test_affine_control_and_independent_walk():
    market = lab.economy(13, proxy="exact")["petrol"]
    assert lab.true_null(market, "brent", "area")
    for cost in (market.brent, market.refined):
        np.testing.assert_allclose(np.diff(cost), np.diff(market.latent), atol=1e-12)
    gate = lab.eligibility(market.price, market.brent)
    assert len(gate["checks"]) == 2 and 36 <= gate["gh_cut"] <= 204
    assert not gate["strict"] or gate["maintained"]
    unrelated = lab.economy(13, cases=("unrelated", "symmetric"))["petrol"]
    assert lab.true_null(unrelated, "latent", "area") is None


def test_cost_order_reselected_price_lag_and_overlap():
    m = lab.economy(81, weeks=300, structure=scenarios.Structure("step", (150,), (5.,)))["petrol"]
    cfg = config.load()
    h = inference.bootstrap(m.price, m.latent, cfg=cfg, draws=5, hypothesis="H1",
                            fixed_cost_order=True, seed=88)
    assert h["fit"].restriction("H1").shape[0] == 9
    assert len(h["selection"]) == 5 and all(s[0] == 8 for s in h["selection"])
    cfg["national"]["threshold"] = "estimate"
    a = inference.bootstrap(m.price, m.latent, cfg=cfg, feasible_split=True, draws=4, seed=88)
    assert ecm.overlap(a["fit"])["available"] and not a["failures"]
    with pytest.raises(ValueError, match="No admissible"):
        ecm.estimate_threshold(np.arange(10.), np.ones((10, 3)), np.arange(10.),
                               groups=[np.arange(5.), np.arange(5., 10.)], min_share=.2)


def test_checkpoint_semantic_corruption(tmp_path):
    spec, _, _ = runner.prepare(json.loads((config.PATH.parent/"validation-demo.json").read_text()))
    with closing(runner._open(tmp_path, spec)) as db:
        wrong = dict(index=0, sample=0, cell=100, fuel="diesel", withheld=True)
        runner._save(db, (0, 0), zlib.compress(json.dumps(wrong).encode()))
        with pytest.raises(ValueError, match="scenario mismatch"):
            list(runner.records(db))


def test_mirrored_market_and_matched_quote_errors():
    structure = scenarios.Structure("two", (130, 320), (6., -4.), .85)
    def market(proxy):
        return lab.economy(31, weeks=480, structure=structure, noise="combined", proxy=proxy)["petrol"]
    cuts, rises = market("one_sided"), market("slow_rise")
    np.testing.assert_array_equal(cuts.price, rises.price)
    np.testing.assert_array_equal(cuts.latent, rises.latent)
    assert cuts.area == pytest.approx(0., abs=1e-10)
    for m in (cuts, rises):
        fit = ecm.fit_ecm(m.price, m.refined)
        mirror = ecm.fit_ecm(110-m.price, 100-m.refined)
        assert mirror.long_run.cuts == fit.long_run.cuts
        assert (mirror.q, mirror.r) == (fit.q, fit.r)
        assert ecm.fit_area(mirror, 8, 10.) == pytest.approx(-ecm.fit_area(fit, 8, 10.), abs=1e-8)


def test_joint_preserves_unknown_and_unavailable(monkeypatch):
    markets = lab.economy(13, proxy="refined_exact")
    def gate(p, cost):
        return {"maintained": False, "strict": False}
    monkeypatch.setattr(lab, "eligibility", gate)
    r = lab.joint(markets, config.load(), seed=21, draws=39, method="basic")
    assert r["primary"]["unavailable"] == 2
    assert r["secondary"]["unavailable"] == 14
    assert r["secondary"]["unidentified"] == 8
    assert not r["numerical_loss"]
    assert not any(v["results"] for v in r["outputs"].values())


def test_aggregate_keeps_primary_and_equivalence_separate():
    # Hand enumerated from the 26 scenario pairs. No estimation.
    reports = {}
    for i in range(101, 127):
        entry = dict(complete=True, cells={})
        for fuel in review.FUELS:
            cell = dict(passed=True, withheld=0)
            if (i <= 108 or i in (110, 112, 114, 120, 122, 124) and fuel == "petrol"
                    or i in (109, 111, 113, 119, 121, 123) and fuel == "diesel"):
                entry["zero"] = dict(passed=True)
            elif (i, fuel) not in ((113, "petrol"), (115, "diesel")):
                cell["equivalence"] = dict(passed=True)
                entry["equiv"] = dict(passed=True)
            entry["cells"][fuel] = cell
        reports[i] = entry
    def score():
        return review.final_gates(reports, review.FUELS)["fuels"]
    assert all(v["primary"] and v["equivalence"] for v in score().values())
    reports[116]["equiv"]["passed"] = False
    assert all(v["primary"] and not v["equivalence"] for v in score().values())
    reports[116]["equiv"]["passed"] = True
    reports[101]["cells"]["petrol"]["passed"] = False
    assert not score()["petrol"]["primary"] and score()["diesel"]["primary"]
    reports[103]["zero"]["passed"] = False
    assert not score()["diesel"]["primary"] and score()["diesel"]["equivalence"]
    del reports[125]["cells"]["diesel"]["equivalence"]
    with pytest.raises(ValueError, match="marginal"):
        score()


def test_counterfeit_failures_and_wrong_budget():
    record = row(np.ones(398))
    record["failed_indices"] = [(399, "failed")]
    with pytest.raises(ValueError, match="indices"):
        review.decision(record, "basic", config.load())
    cfg = config.load()
    cfg["validation"]["screen_samples"] = 1
    with pytest.raises(ValueError, match="budget"):
        review.cell_summary([record], "basic", 0, "screen", cfg)
