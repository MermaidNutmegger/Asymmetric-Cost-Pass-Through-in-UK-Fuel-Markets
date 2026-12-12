from datetime import date, datetime, timedelta

import pandas as pd
import pytest

from rf.costs import align_costs, crude_cost_ppl, duty, pretax_price, reference_day, vat


@pytest.mark.parametrize("start,old,new", [
    ("2003-10-01", 45.82, 47.10), ("2006-12-07", 47.10, 48.35),
    ("2007-10-01", 48.35, 50.35), ("2008-12-01", 50.35, 52.35),
    ("2009-04-01", 52.35, 54.19), ("2009-09-01", 54.19, 56.19),
    ("2010-04-01", 56.19, 57.19), ("2010-10-01", 57.19, 58.19),
    ("2011-01-01", 58.19, 58.95),
])
def test_duty_changes(start, old, new):
    assert duty(date.fromisoformat(start) - timedelta(days=1)) == old
    assert duty(start) == new


@pytest.mark.parametrize("year,old,new", [(2011, 58.95, 57.95), (2022, 57.95, 52.95)])
def test_evening_cuts(year, old, new):
    assert duty(datetime.fromisoformat(f"{year}-03-23T17:59:59Z")) == old
    assert duty(datetime.fromisoformat(f"{year}-03-23T18:00:00Z")) == new
    assert duty(datetime.fromisoformat(f"{year}-03-23T19:00:00+01:00")) == new


def test_sample_and_announcement_boundaries():
    assert duty("2003-01-01") == 45.82
    assert duty("2022-03-21") == duty("2022-03-22") == 57.95
    assert duty("2022-03-28") == duty("2026-09-01") == duty("2026-12-07") == 52.95
    for invalid in ("2002-12-31", "2027-07-01", datetime(2022, 3, 23, 18)):
        with pytest.raises(ValueError):
            duty(invalid)


@pytest.mark.parametrize("day,old,new", [
    ("2008-12-01", .175, .15), ("2010-01-01", .15, .175), ("2011-01-04", .175, .20)
])
def test_vat_changes(day, old, new):
    assert vat(date.fromisoformat(day) - timedelta(days=1)) == old
    assert vat(day) == new


def test_conversions():
    assert round(crude_cost_ppl(100, 1.25), 2) == 50.32
    assert pretax_price(120, "2022-03-22") == pytest.approx(42.05)
    assert pretax_price(115, "2008-12-01") == pytest.approx(47.65)
    assert pretax_price(117.50, "2011-01-03") == pytest.approx(41.05)
    with pytest.raises(ValueError):
        crude_cost_ppl(100, 0)


def test_holiday_and_no_lookahead():
    dates = pd.date_range("2024-08-20", periods=9)
    assert reference_day("2024-08-26", {dates[6]}) == dates[7]
    assert reference_day("2024-08-26", {dates[6], dates[7]}) == dates[8]
    # Six days at 100p, then the FX rate doubles on the final day.
    # Wednesday's oil and FX quotations must not enter Tuesday's observation.
    oil = pd.Series([158.987, 500], index=dates[[0, 8]])
    fx = pd.Series([1, 1, 2, 1], index=dates[[0, 4, 7, 8]])
    row = align_costs(oil, fx, [dates[7]]).iloc[0]
    assert row.reference_ppl == pytest.approx(50)
    assert row.trailing_ppl == pytest.approx(650 / 7)
    with pytest.raises(ValueError):
        align_costs(oil, fx, [dates[0]])

def test_product_gallons_and_fx():
    dates = pd.date_range("2024-03-01", periods=7)
    quote = pd.Series([3.785411784] * 7, index=dates)
    fx = pd.Series([2.0] * 7, index=dates)
    costs = align_costs(quote, fx, [dates[-1]], product=True)
    assert costs.reference_ppl.iloc[0] == pytest.approx(50)
    assert costs.trailing_ppl.iloc[0] == pytest.approx(50)


def test_no_same_day_quote_and_equal_trading_weights():
    from rf.costs import prior_week

    days = pd.bdate_range("2026-06-01", periods=6)
    oil = pd.Series([158.987] * 4 + [317.974, 999], index=days)
    fx = pd.Series(1.0, index=days)
    result = prior_week(oil, fx, [days[-1]])
    assert result.trailing_ppl.iloc[0] == pytest.approx(1000 / 7)
    assert result.five_trading_ppl.iloc[0] == pytest.approx(120)
    oil.iloc[-1], fx.iloc[-1] = 1, 5
    pd.testing.assert_frame_equal(result, prior_week(oil, fx, [days[-1]]))
