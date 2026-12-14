"""Synthetic checks of the draft design. No fitted samples or seed access."""
import csv
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pytest

from rf.validation import config, ecm, preview, runner, scenarios


PAIRS = Path(__file__).resolve().parents[2] / "docs/qualification-pairs.csv"
CALIBRATIONS = {"A": (.30, -.15, .12666632810322648),
                "B": (.45, -.25, .1258078424412163)}


def level_path(params, slope, step):
    """Solve in levels with a constant post-shift cost, directly from the DGP."""
    levels = [0., 0.]
    for t in range(8):
        gap = levels[-1] - (slope * step if t else 0.)
        side = "p" if step > 0 else "n"
        direct = params[f"dc{side}_{t}"] * step if t < 3 else 0.
        adjust = params["u_pos" if gap > 0 else "u_neg"]
        levels.append((1 + params["dp_1"]) * levels[-1] - params["dp_1"] * levels[-2]
                      + params["const"] + direct + adjust * gap)
    return np.array(levels[2:])


@pytest.mark.parametrize("calibration", CALIBRATIONS)
@pytest.mark.parametrize("case", ["symmetric", "offset", "offset_large", "up", "down",
                                  "short", "correction", "plus4", "minus4"])
def test_known_truth_in_levels(calibration, case):
    scale, theta, boundary = CALIBRATIONS[calibration]
    actual = {"plus4": "up", "minus4": "down"}.get(case, case)
    strength = boundary if case != actual else .30
    for b in ([1.] if case != actual else [.85, 1., 1.15]):
        params = scenarios.coefficients(actual, scale, theta, strength, b)
        baseline = level_path(params, b, 0.)
        rise, fall = (level_path(params, b, x) - baseline for x in (10., -10.))
        got = ecm.response_paths(params, 2, 1, b, 8, 10.)
        np.testing.assert_allclose(got.rise, rise, atol=1e-11, rtol=0)
        np.testing.assert_allclose(got.fall, fall, atol=1e-11, rtol=0)
        target = {"symmetric": 0., "offset": 0., "offset_large": 0.,
                  "plus4": 4., "minus4": -4.}.get(case)
        if target is not None:
            assert (rise + fall).sum() == pytest.approx(target, abs=1e-9)
        if case.startswith("offset"):
            assert min(rise + fall) < 0 < max(rise + fall)


def test_final_pairs_have_partial_nulls_and_boundaries():
    with PAIRS.open(encoding="utf8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len({r["id"] for r in rows}) == len(rows) == 28
    assert sum(r["stage"] == "both" for r in rows) == 6
    final = [r for r in rows if r["stage"] in ("both", "final")]
    assert len(final) == 26 and all(r["benchmark"] == "refined" for r in final)
    for rho in ("0", "0.5", "0.8"):
        pairs = [r for r in final if r["rho"] == rho]
        for true_nulls in ({"symmetric", "offset", "offset_large"},
                           {"plus4", "minus4", "up", "down", "correction"}):
            masks = {(r["petrol"] in true_nulls, r["diesel"] in true_nulls) for r in pairs}
            assert {(True, True), (True, False), (False, True)} <= masks
    for fuel in ("petrol", "diesel"):
        for cal in CALIBRATIONS:
            assert {"plus4", "minus4"} <= {r[fuel] for r in final if r["calibration"] == cal}


def test_preview_workload_and_every_assigned_truth():
    totals = preview.summary()
    assert totals["screen"]["cells"] == 42 and totals["diagnostic"]["cells"] == 14
    assert totals["screen"]["draws"] + totals["diagnostic"]["draws"] == 2228800
    assert totals["final"] == dict(cells=52, samples=26000, draws=10374000)
    pairs = preview.read_pairs()
    for stage, candidate, cell in preview.assignments(pairs):
        row = pairs[cell.number]
        label = row[cell.fuel]
        if stage == "final":
            assert candidate is None
        if candidate and candidate.first_stage == "differences":
            assert cell.fuel == "petrol"
        _, slope = cell.structure.path(np.linspace(30., 70., 1068))
        coef = scenarios.coefficients(cell.case, cell.scale, cell.theta, cell.strength, slope)
        gap = level_path(coef, slope, 10.) + level_path(coef, slope, -10.) - 2*level_path(coef, slope, 0.)
        truth = gap.sum()
        if label in ("plus4", "minus4"):
            assert truth == pytest.approx(4 if label == "plus4" else -4, abs=1e-9)
        elif label in ("symmetric", "offset", "offset_large"):
            assert abs(truth) < 1e-9
        elif label == "short":
            assert 0 < truth < 4
        else:
            assert (-truth if label == "down" else truth) > 4


@pytest.mark.parametrize("old,new", [("102,both", "101,both"), ("101,both", "101,final"),
                                     ("0,symmetric,symmetric", "0,symmetric,up")])
def test_reject_inconsistent_draft(tmp_path, old, new):
    path = tmp_path/"pairs.csv"
    path.write_text(PAIRS.read_text().replace(old, new, 1))
    with pytest.raises(ValueError):
        preview.summary(path)


def headers(stage, finalists, pins):
    """Fabricate metadata without preparing real plans, loading costs or opening a seed."""
    by_candidate = {}
    source = runner._sources()
    for purpose, candidate, spec in preview.assignments(preview.read_pairs()):
        if (purpose == "final") != (stage == "final"):
            continue
        interval = "compare"
        if stage == "final":
            if spec.fuel not in finalists:
                continue
            name, interval = finalists[spec.fuel]
            candidate = preview.Candidate(name)
        by_candidate.setdefault((candidate, interval), []).append(asdict(spec))
    for (candidate, interval), cells in by_candidate.items():
        cfg = config.load()
        cfg["national"].update(asdict(candidate), interval=interval)
        plan = dict(stage=stage, samples=200 if stage == "screen" else 500,
                    draws=199 if stage == "screen" else 399, hypothesis="area", cells=cells)
        header = dict(settings=cfg, sources=source, versions=["fixture"], plan=plan,
                      costs={s["benchmark"]: pins[s["benchmark"]] for s in cells},
                      spec_hash=runner._hash(runner._json([plan, cfg]).encode()))
        if stage == "final":
            header["commitment"] = (config.PATH.parent/"validation-final.sha256").read_text().strip()
        yield header


@pytest.mark.parametrize("finalists", [None, {"diesel": ("unit", "basic")},
                                       {"petrol": ("differences", "percentile"),
                                        "diesel": ("static", "studentised")}])
def test_proposed_bundles(finalists):
    stage = "final" if finalists else "screen"
    pins = dict(gasoline="a", ulsd="b", brent="c")
    bundle = list(headers(stage, finalists, pins))
    def check(entries):
        preview.verify_bundle(entries, stage, pair_digest=preview.summary()["pairs_sha256"],
                              cost_digests=pins, finalists=finalists)
    check(bundle[::-1])
    with pytest.raises(ValueError, match="Missing"):
        check(bundle[:-1])
    with pytest.raises(ValueError, match="Duplicate"):
        check(bundle + [bundle[0]])
    altered = deepcopy(bundle)
    altered[0]["costs"] = {}
    with pytest.raises(ValueError, match="cost"):
        check(altered)
    altered = deepcopy(bundle)
    altered[0]["settings"]["national"]["hac_lags"] = 7
    with pytest.raises(ValueError, match="settings"):
        check(altered)
