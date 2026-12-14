"""Known-truth experiments. Only the cost path may come from observed markets."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from rf.costs import prior_week
from rf.national import PRODUCTS, holidays, raw_file, read_brent, read_eia, read_fx
from rf.overview import survey_date
from . import ecm


def market_costs():
    """Rebuild the D15 windows from calendar data, without opening retail prices."""
    weeks = pd.date_range("2006-06-26", "2026-12-07", freq="W-MON")
    days = holidays(raw_file("bank_holidays"), raw_file("gov_holidays"))
    # These are the two non-Monday survey labels in the common window.
    exceptions = {pd.Timestamp("2007-04-09"): pd.Timestamp("2007-04-10"),
                  pd.Timestamp("2013-08-26"): pd.Timestamp("2013-08-28")}
    survey = [survey_date(exceptions.get(w, w), days) for w in weeks]
    fx = read_fx(raw_file("fx"))
    series = {"brent": read_brent(raw_file("brent").read_text(encoding="latin1"))}
    for name, (_, title) in PRODUCTS.items():
        series[name] = read_eia(raw_file(name).read_text(encoding="latin1"), title, "Dollars per Gallon")
    return pd.DataFrame({key: prior_week(quotes, fx, survey, product=key != "brent").trailing_ppl.to_numpy()
                         for key, quotes in series.items()}, index=weeks)


def shocks(length, rho, seed):
    """Paired innovations. All estimators receive copies of the same synthetic sample."""
    if not -1 <= rho <= 1:
        raise ValueError("Invalid correlation")
    x, z = np.random.default_rng(seed).standard_normal((2, length))
    return x, rho * x + np.sqrt(1 - rho**2) * z


def coefficients(case, scale=.30, theta=-.15, strength=.30, slope=1.):
    """Two cost lags, one price lag. Offsetting alternatives have *exactly* zero area."""
    if scale <= 0 or not -1 < theta < 0 or not 0 < strength < 1:
        raise ValueError("Invalid calibration")
    coef = dict(const=0., dp_1=.10, u_neg=theta, u_pos=theta)
    for i, weight in enumerate((.45, .25, .10)):
        coef[f"dcp_{i}"] = coef[f"dcn_{i}"] = scale * weight
    if case in ("offset", "offset_large"):
        coef["dcp_0"] += .04 if case == "offset" else .12

        def target(speed):
            coef["u_pos"] = speed
            return ecm.area(coef, 2, 1, slope, 8, 10.)

        coef["u_pos"] = brentq(target, -.99, theta, xtol=1e-13)
    elif case == "equal_sum":
        # Opposite changes in impact and lag one violate H1 while preserving H2.
        transfer = strength * coef["dcp_1"]
        coef["dcp_0"] += transfer
        coef["dcp_1"] -= transfer
    elif case in ("up", "down", "short", "correction"):
        if case != "correction":
            side = "p" if case == "down" else "n"
            for i in range(3):
                coef[f"dc{side}_{i}"] *= 1 - strength
        if case != "short":
            coef["u_neg" if case == "down" else "u_pos"] *= 1 - strength
    elif case != "symmetric":
        raise ValueError("Unknown response design")
    return coef


@dataclass(frozen=True)
class Structure:
    form: str
    dates: tuple = ()
    sizes: tuple = ()
    slope: float = 1.

    def path(self, cost):
        expected = {"stable": (0, 0), "step": (1, 1), "two": (2, 2),
                    "ramp": (2, 1), "slope": (1, 1)}
        if expected.get(self.form) != (len(self.dates), len(self.sizes)):
            raise ValueError("Invalid structural design")
        if any(not 0 < k < len(cost) for k in self.dates) or tuple(sorted(set(self.dates))) != self.dates:
            raise ValueError("Invalid change dates")
        t = np.arange(len(cost))
        eq = 7. + self.slope * cost
        if self.form == "ramp":
            a, b = self.dates
            eq += self.sizes[0] * np.clip((t - a) / (b - a), 0., 1.)
        elif self.form == "slope":
            k = self.dates[0]
            eq += self.sizes[0] * (cost - cost[k]) * (t >= k)
        else:
            for k, size in zip(self.dates, self.sizes):
                eq += size * (t >= k)
        return eq, self.slope + (self.sizes[0] if self.form == "slope" else 0.)


def generate(cost, innovations, structure, case, *, horizon=8, shock=10., **calibration):
    """Independent recursion for simulated prices. No fitted coefficients or retail data."""
    x, eps = np.asarray(cost, float), np.asarray(innovations, float)
    if x.ndim != 1 or x.shape != eps.shape or not np.isfinite([x, eps]).all():
        raise ValueError("Unmatched cost and noise paths")
    eq, slope = structure.path(x)
    if case.startswith("offset") and horizon != 8:
        raise ValueError("Offsetting cases are tuned for eight weeks")
    coef = coefficients(case, slope=slope, **calibration)
    p = np.empty_like(x)
    p[0] = eq[0]
    delta, dx = 0., np.diff(x, prepend=x[0])
    for t in range(1, len(x)):
        u = p[t-1] - eq[t-1]
        delta = coef["dp_1"] * delta + u * coef["u_pos" if u > 0 else "u_neg"] + eps[t]
        for lag in range(min(t, 3)):
            change = dx[t-lag]
            delta += change * coef[("dcp_" if change > 0 else "dcn_") + str(lag)]
        p[t] = p[t-1] + delta
    return p, ecm.area(coef, 2, 1, slope, horizon, shock)
