"""Exploratory stability checks. No asymmetric response models are fitted here."""
import numpy as np
import pandas as pd
from statsmodels.tsa.stattools import adfuller, zivot_andrews

from rf.costs import align_costs, pretax_price, prior_week
from rf.groundwork import FIRST_WEEK, LAST_WEEK, MAX_LAG, make_panel, diagnostics
from rf.national import monthly_cpi, PRODUCTS, read_brent, read_eia, raw_file, read_fx
from rf.overview import weekly
from rf.provenance import REPO_ROOT

# Gregory and Hansen (1996), one regressor, 5% critical values. See SOURCES.
CRITICAL = {"C": -4.61, "C/S": -4.95}
TRIM = 0.15
PAIRS = (("petrol_pretax", "gasoline"), ("diesel_pretax", "ulsd"),
         ("petrol_pretax", "brent"), ("diesel_pretax", "brent"))


def fit_shift(price, cost, cut, model):
    """cut is the first row in the later regime. C/S also lets the slope change."""
    if model not in CRITICAL or not 0 < cut < len(cost):
        raise ValueError("Invalid change point or model")
    step = (np.arange(len(cost)) >= cut).astype(float)
    cols = [np.ones(len(cost)), cost, step]
    if model == "C/S":
        cols.append(step * cost)
    design = np.column_stack(cols)
    beta, _, rank, _ = np.linalg.lstsq(design, price, rcond=None)
    if rank != design.shape[1]:
        raise ValueError("Singular break regression")
    return beta, price - design @ beta


def search(price, cost, model):
    """Profile all admissible dates. ADF on fitted residuals has no extra constant."""
    if not price.index.equals(cost.index) or price.isna().any() or cost.isna().any():
        raise ValueError("Unmatched or incomplete series")
    if not price.index.equals(pd.date_range(price.index[0], price.index[-1], freq="W-MON")):
        raise ValueError("Require one observation each week")
    y, x = price.to_numpy(), cost.to_numpy()
    results = []
    for cut in range(int(TRIM * len(x)), int((1 - TRIM) * len(x)) + 1):
        beta, errors = fit_shift(y, x, cut, model)
        test = adfuller(errors, regression="n", maxlag=MAX_LAG, autolag="BIC", result_object=True)
        results.append(dict(price=price.name, cost=cost.name, model=model,
                            first_post=price.index[cut], statistic=test.statistic,
                            critical_5pct=CRITICAL[model], lags=test.lags,
                            intercept_change=beta[2], slope_before=beta[1],
                            slope_after=beta[1] + (beta[3] if model == "C/S" else 0),
                            positive_before=(errors[:cut] > 0).mean(),
                            positive_after=(errors[cut:] > 0).mean()))
    return pd.DataFrame(results)


def working_day_panel(prior_day=False, trading=False, *, roll_all=False):
    """Reconstruct working-day observation dates and apply matching tax boundaries."""
    panel = weekly(roll_all=roll_all).loc[FIRST_WEEK:LAST_WEEK].copy()
    def compare(quotes, product):
        if prior_day or trading:
            costs = prior_week(quotes, fx, panel.working_day, product=product)
            return costs["five_trading_ppl" if trading else "trailing_ppl"].to_numpy()
        return align_costs(quotes, fx, panel.working_day, product=product).trailing_ppl.to_numpy()

    fx = read_fx(raw_file("fx"))
    for name, (_, title) in PRODUCTS.items():
        quotes = read_eia(raw_file(name).read_text(encoding="latin1"), title, "Dollars per Gallon")
        panel[name] = compare(quotes, True)
    brent = read_brent(raw_file("brent").read_text(encoding="latin1"))
    panel["brent"] = compare(brent, False)
    for fuel in ("petrol", "diesel"):
        panel[fuel + "_pretax"] = [pretax_price(p, d.date())
                                   for p, d in zip(panel[fuel], panel.working_day)]
    return panel[["petrol_pretax", "diesel_pretax", "gasoline", "ulsd", "brent"]]


def unit_breaks(panel):
    """Zivot–Andrews with intercept or intercept plus trend break, using BIC."""
    rows = []
    for name in panel:
        for terms in ("c", "ct"):
            stat, prob, critical, lag, point = zivot_andrews(
                panel[name].to_numpy().copy(), trim=TRIM, maxlag=MAX_LAG,
                regression=terms, autolag="BIC")
            rows.append(dict(series=name, terms=terms, statistic=stat, p=prob,
                             critical_5pct=critical["5%"], lags=lag,
                             break_index_date=panel.index[point]))
    return pd.DataFrame(rows)


def deflated(panel, path):
    """ONS D7BT. Only complete published CPI months, at 2015 prices, ex post."""
    monthly = monthly_cpi(path)
    index = pd.PeriodIndex(panel.index, freq="M")
    available = index <= max(monthly)
    factors = pd.Series(index[available].map(monthly), index=panel.index[available])
    if factors.isna().any() or (factors <= 0).any():
        raise ValueError("CPI missing or invalid inside sample")
    return panel.loc[available].div(factors / 100, axis=0)


def export_checks():
    """Export the two inputs for a separate, optional Phillips–Ouliaris check."""
    folder = REPO_ROOT / "data/processed/groundwork"
    folder.mkdir(parents=True, exist_ok=True)
    for name, panel in (("printed", make_panel()),
                        ("all_holidays", working_day_panel(True, roll_all=True)),
                        ("prior_close", working_day_panel(True))):
        panel[["petrol_pretax", "brent"]].to_csv(folder / f"{name}_check.csv")


def run():
    """Keep the original diagnostic panel distinct from holiday timing sensitivities."""
    folder = REPO_ROOT / "data/processed/groundwork"
    folder.mkdir(parents=True, exist_ok=True)
    records, profiles, unit = [], [], []
    diagnostics(working_day_panel(True), folder / "prior_close")
    for timing, panel in (("printed", make_panel()), ("working", working_day_panel()),
                          ("prior_close", working_day_panel(True)),
                          ("all_holidays", working_day_panel(True, roll_all=True)),
                          ("five_trading", working_day_panel(trading=True)),
                          ("real", deflated(working_day_panel(True), raw_file("cpi")))):
        unit.append(unit_breaks(panel).assign(timing=timing))
        for price, cost in PAIRS:
            for model in CRITICAL:
                profile = search(panel[price], panel[cost], model).assign(timing=timing)
                profiles.append(profile)
                records.append(profile.loc[profile.statistic.idxmin()])
        print(f"Completed {timing}", flush=True)
    pd.concat(profiles).to_csv(folder / "break_profiles.csv", index=False)
    pd.DataFrame(records).to_csv(folder / "break_minima.csv", index=False)
    pd.concat(unit).to_csv(folder / "unit_breaks.csv", index=False)


if __name__ == "__main__":
    run()
