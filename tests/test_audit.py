import csv
import io
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from rf.archive_audit import audit_csv, brand_key
from rf.breaks import fit_shift, deflated, search
from rf.design_power import design, simulate


def test_duplicate_conflict_age_and_brand():
    text = io.StringIO()
    writer = csv.writer(text)
    writer.writerow(["forecourts.node_id", "forecourts.brand_name",
                     "forecourts.fuel_price.E10", "forecourts.fuel_price.B7S",
                     "forecourts.price_change_effective_timestamp.E10"])
    row = ["a", " Dealer  One ", "145", "", "Mon Jun 01 2026 12:00:00 GMT+0000"]
    writer.writerows([row, row, ["a", "Other", "146", "140", ""]])
    stats, ids = audit_csv(text.getvalue().encode(), datetime(2026, 6, 15, 12, tzinfo=timezone.utc))
    assert ids == {"a"}
    assert stats["duplicate_id"] == 2 and stats["conflicting_duplicates"] == 1
    assert stats["E10_older_7"] == 2 and stats["E10_older_14"] == 0
    assert stats["B7S_no_time"] == 1
    assert brand_key(row[1]) == "dealer one"
    assert brand_key("TEXACO") == brand_key("Texaco")


@pytest.mark.parametrize("model,extra", [("C", 0), ("C/S", 3)])
def test_known_break_sign_and_slope(model, extra):
    x = np.arange(10.)
    y = 2 + 4*x + (x >= 5)*(7 + extra*x)
    params, residual = fit_shift(y, x, 5, model)
    np.testing.assert_allclose(params, [2, 4, 7] + ([3] if extra else []))
    np.testing.assert_allclose(residual, 0, atol=1e-10)
    with pytest.raises(ValueError):
        fit_shift(y, x, 0, model)


def test_search_finds_large_level_change():
    rng = np.random.default_rng(20261212)
    dates = pd.date_range("2020-01-06", periods=160, freq="W-MON")
    x = pd.Series(rng.normal(size=160).cumsum(), index=dates)
    y = 2 * x + rng.normal(size=160) + 30 * (np.arange(160) >= 80)
    profile = search(y, x, "C")
    # Minimising a noisy ADF profile need not recover the precise generating week.
    closest = profile.loc[profile.statistic.idxmin(), "first_post"]
    assert abs(closest - dates[80]) <= pd.Timedelta(weeks=1)
    # Verify indexing separately by recomputing the regression at the known cut.
    from statsmodels.tsa.stattools import adfuller
    _, errors = fit_shift(y.to_numpy(), x.to_numpy(), 80, "C")
    actual = adfuller(errors, maxlag=12, regression="n", autolag="BIC", result_object=True)
    assert profile.set_index("first_post").loc[dates[80], "statistic"] == pytest.approx(actual.statistic)
    with pytest.raises(ValueError):
        search(y.drop(dates[42]), x.drop(dates[42]), "C")


def test_deflation_and_unreleased_month(tmp_path):
    p = tmp_path / "cpi.csv"
    p.write_text("CDID,D7BT\n2026 JAN,125\n2026 FEB,150\n")
    series = pd.DataFrame({"price": [50., 60., 70.]}, index=pd.to_datetime(
        ["2026-01-05", "2026-02-02", "2026-03-02"]))
    assert deflated(series, p).price.tolist() == [40., 40.]
    p.write_text("CDID,D7BT\n2026 JAN,125\n2026 MAR,150\n")
    with pytest.raises(ValueError, match="missing"):
        deflated(series, p)


def test_power_design_preserves_gaps_and_scale():
    rng = np.random.default_rng(20261212)
    delta = pd.Series(rng.normal(size=90))
    delta.iloc[30] = np.nan
    assert not set(range(30, 37)).intersection(design(delta).index)
    assert simulate(2 * delta, 0) == pytest.approx(simulate(delta, 0) / 2)
    with pytest.raises(ValueError):
        simulate(delta.abs(), 0)


def test_age_filters_lose_catch_up_cuts():
    from rf.quote_audit import compare
    old = {"slow": (140, 16), "fast": (140, 7), "flat": (150, 31), "gone": (180, 90)}
    new = {"slow": (130, 0), "fast": (139, 0), "flat": (150, 32), "new": (140, 0)}
    assert compare(old, new) == dict(pairs=3, cuts=2, lost_7=1, lost_14=1, lost_30=0)


def test_horizon_and_tax_boundaries():
    from rf.overview import survey_date
    series = pd.Series(np.arange(50))
    assert design(series).shape == (37, 28)
    assert design(series, 21).shape == (30, 42)
    for label in pd.to_datetime(["2009-08-31", "2011-01-03"]):
        assert survey_date(label, [label]) == label
        assert survey_date(label, [label], roll_all=True) == label + pd.Timedelta(days=1)
    ordinary = pd.Timestamp("2024-05-06")
    assert survey_date(ordinary, [ordinary]) == ordinary + pd.Timedelta(days=1)


def test_placebo_uses_matched_ids_and_fixed_groups():
    from rf.quote_audit import placebo_gap
    before = {str(i): (135, 4) for i in range(40)}
    after = {str(i): (132, 0) for i in reversed(range(40))}
    after["entrant"] = (100, 1)
    assert placebo_gap(before, after) == 0
    with pytest.raises(ValueError, match="Empty placebo"):
        placebo_gap({}, after)
