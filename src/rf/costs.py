"""Convert daily oil costs and undo VAT and road duty in the right order."""
from datetime import date, datetime, time
from math import isfinite
from zoneinfo import ZoneInfo

import pandas as pd

# EIA petroleum definitions and NASA Report 78-182, linked in docs/SOURCES.md.
LITRES_PER_US_GALLON = 3.785411784
LITRES_PER_BARREL = round(42 * LITRES_PER_US_GALLON, 3)
PENCE_PER_POUND = 100  # Sterling minor unit. See docs/SOURCES.md.
LONDON = ZoneInfo("Europe/London")

# HMRC historical hydrocarbon oils duty rates, ULSP/ULSD and successor columns.
# Values in pence/litre. First row is a coverage boundary, not a rate change.
# Dates without times are daily observations. The two intraday cuts are below.
DUTY = (
    (date(2003, 1, 1), 45.82),
    (date(2003, 10, 1), 47.10),
    (date(2006, 12, 7), 48.35),
    (date(2007, 10, 1), 50.35),
    (date(2008, 12, 1), 52.35),
    (date(2009, 4, 1), 54.19),
    (date(2009, 9, 1), 56.19),
    (date(2010, 4, 1), 57.19),
    (date(2010, 10, 1), 58.19),
    (date(2011, 1, 1), 58.95),
    (date(2011, 3, 23), 57.95),
    (date(2022, 3, 23), 52.95),
)
# Treasury Budget 2021 Annex A and Fuel Duty rates 2022-23, UK local time.
EVENING_CUTS = {date(2011, 3, 23), date(2022, 3, 23)}
CUT_TIME = time(18)
# HMRC VATTOS7410 and GOV.UK VAT rates. Fractions of the VAT-exclusive price.
VAT = (
    (date(2003, 1, 1), 0.175),
    (date(2008, 12, 1), 0.15),
    (date(2010, 1, 1), 0.175),
    (date(2011, 1, 4), 0.20),
)
# HMRC extension to July 2027. Recheck legislation before extending coverage.
END = date(2027, 7, 1)


def _uk_time(when):
    """A date means the start of that UK day. Intraday observations need an offset."""
    if isinstance(when, str):
        when = date.fromisoformat(when)
    if isinstance(when, datetime):
        if when.utcoffset() is None:
            raise ValueError("Intraday timestamps must be timezone-aware")
        local = when.astimezone(LONDON)
    else:
        local = datetime.combine(when, time.min, tzinfo=LONDON)
    if not DUTY[0][0] <= local.date() < END:
        raise ValueError("Outside verified tax coverage")
    return local


def duty(when):
    """Main road duty in pence/litre, including the two 6 pm cuts."""
    local = _uk_time(when)
    for day, rate in reversed(DUTY):
        if day == local.date() and day in EVENING_CUTS and local.time() < CUT_TIME:
            continue
        if day <= local.date():
            return rate
    raise ValueError("No applicable duty")


def vat(when):
    """Return standard VAT as a fraction for a UK observation date."""
    day = _uk_time(when).date()
    return next(rate for start, rate in reversed(VAT) if day >= start)


def pretax_price(pump_ppl, when):
    """VAT includes duty in its base, so remove VAT first (CMA road fuel review)."""
    if not isfinite(pump_ppl) or pump_ppl <= 0:
        raise ValueError("Invalid pump price")
    return pump_ppl / (1 + vat(when)) - duty(when)


def crude_cost_ppl(usd_per_barrel, usd_per_gbp):
    """Convert a same-day cost into sterling before converting barrels to litres."""
    if not isfinite(usd_per_gbp) or usd_per_gbp <= 0 or not isfinite(usd_per_barrel):
        raise ValueError("Invalid cost or exchange rate")
    return usd_per_barrel / usd_per_gbp / LITRES_PER_BARREL * PENCE_PER_POUND


def reference_day(label, holidays):
    """Model a holiday delay without moving an explicit later label backwards."""
    day = pd.Timestamp(label)
    while day.weekday() >= 5 or day in holidays:
        day += pd.Timedelta(days=1)
    return day


def align_costs(quotes, fx, reference_dates, *, product=False):
    """D1 candidates, with no future observations. Return quote ages for audit."""
    dates = pd.DatetimeIndex(reference_dates)
    if dates.empty or dates.hasnans:
        raise ValueError("Reference dates required")
    calendar = pd.date_range(dates.min() - pd.Timedelta(days=6), dates.max())
    daily = pd.DataFrame(index=calendar)
    for name, series in (("quote", quotes), ("fx", fx)):
        if not series.index.is_unique or not series.index.is_monotonic_increasing:
            raise ValueError("Dates must be sorted and unique")
        series = series.dropna()
        daily[name] = series.reindex(calendar, method="ffill")
        origin = series.index.to_series().reindex(calendar, method="ffill")
        daily[name + "_age"] = (calendar - origin).dt.days
    # D6 caps the carry at the longest observed gap. Fail on new outages.
    if daily.isna().any().any() or daily.quote_age.max() > 8 or daily.fx_age.max() > 4:
        raise ValueError("Insufficient daily cost or exchange-rate coverage")
    if (daily.fx <= 0).any() or not all(isfinite(x) for x in daily.quote):
        raise ValueError("Invalid quotation or FX rate")
    if product:
        daily["reference_ppl"] = daily.quote / daily.fx / LITRES_PER_US_GALLON * PENCE_PER_POUND
    else:
        daily["reference_ppl"] = [crude_cost_ppl(c, x) for c, x in zip(daily.quote, daily.fx)]
    daily["trailing_ppl"] = daily.reference_ppl.rolling(7).mean()
    return daily.loc[dates].reset_index(drop=True)


def prior_week(quotes, fx, survey_days, *, product=False):
    """Average seven days ending before survey, plus a matched trading-day check."""
    cutoff = pd.DatetimeIndex(survey_days) - pd.Timedelta(days=1)
    costs = align_costs(quotes, fx, cutoff, product=product)
    common = pd.concat([quotes.rename("quote"), fx.rename("fx")], axis=1).dropna().sort_index()
    if (common.fx <= 0).any():
        raise ValueError("Invalid common-day exchange rate")
    litres = LITRES_PER_US_GALLON if product else LITRES_PER_BARREL
    daily = common.quote / common.fx * PENCE_PER_POUND / litres
    five = daily.rolling(5).mean().reindex(cutoff, method="ffill")
    if five.isna().any():
        raise ValueError("Insufficient common trading days")
    costs["five_trading_ppl"] = five.to_numpy()
    return costs
