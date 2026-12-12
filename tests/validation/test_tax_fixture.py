"""Check the dated tax tables against DESNZ's own columns, offline."""
from datetime import date, timedelta

import pytest

from rf.costs import duty, vat
from rf.national import read_pumps
from rf.provenance import REPO_ROOT

FIXTURES = REPO_ROOT / "fixtures" / "desnz"


@pytest.fixture(scope="module")
def weeks():
    older = next(FIXTURES.glob("pump_2003_*.csv"))
    newer = next(FIXTURES.glob("pump_2018_*.csv"))
    return read_pumps(older, newer)


def test_every_printed_date_matches_published_duty_and_vat(weeks):
    assert len(weeks) == 1227
    for row in weeks.itertuples():
        when = row.date.date()
        assert row.duty_p == row.duty_d == pytest.approx(duty(when)), when
        assert row.vat_p == row.vat_d == pytest.approx(100 * vat(when)), when


@pytest.mark.parametrize("label, published, changed", [
    (date(2009, 8, 31), (54.19, 15.0), "duty"),
    (date(2011, 1, 3), (58.95, 17.5), "vat"),
])
def test_rolling_these_holiday_labels_forward_would_change_a_tax(weeks, label, published, changed):
    # Why D15 keeps the printed date in these two weeks: DESNZ's columns use the label's rates.
    row = weeks[weeks.date.dt.date == label].iloc[0]
    assert (row.duty_p, row.vat_p) == published
    nxt = label + timedelta(days=1)
    rolled = (duty(nxt), 100 * vat(nxt))
    assert rolled != published and (rolled[0] != published[0]) == (changed == "duty")
