"""Pre-registration groundwork only. No asymmetric ECM or competition estimation."""
from pathlib import Path

import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller, coint, kpss

from rf.costs import align_costs
from rf.national import PRODUCTS, raw_file, read_eia, read_fx
from rf.overview import weekly
from rf.provenance import REPO_ROOT

# Proposed choices fixed in docs/ANALYSIS_PLAN.md before diagnostic runs.
MAX_LAG = 12
FIRST_WEEK = "2006-06-26"
LAST_WEEK = "2026-12-07"


def make_panel():
    """Use identical weeks and the same sterling conversion for all four pairs."""
    panel = weekly().loc[FIRST_WEEK:LAST_WEEK].copy()
    expected = pd.date_range(FIRST_WEEK, LAST_WEEK, freq="W-MON")
    if not panel.index.equals(expected):
        raise ValueError("Common diagnostic sample incomplete")
    fx = read_fx(raw_file("fx"))
    for name, (_, title) in PRODUCTS.items():
        html = raw_file(name).read_text(encoding="latin1")
        quotes = read_eia(html, title, "Dollars per Gallon")
        costs = align_costs(quotes, fx, panel.date, product=True)
        panel[name] = costs.trailing_ppl.to_numpy()
    return panel[["petrol_pretax", "diesel_pretax", "gasoline", "ulsd", "date_trailing_ppl"]].rename(
        columns={"date_trailing_ppl": "brent"})


def roots(series):
    """ADF tests a unit root. KPSS tests stationarity. Report censored p-values."""
    rows = []
    for transform, deterministic in (("level", "c"), ("level", "ct"), ("difference", "c")):
        values = series if transform == "level" else series.diff().dropna()
        a = adfuller(values, maxlag=MAX_LAG, regression=deterministic, autolag="BIC", result_object=True)
        k = kpss(values, regression=deterministic, nlags="auto", result_object=True)
        # statsmodels documents the KPSS interpolation boundaries at 1% and 10%.
        k_prob = {0.01: "<=0.01", 0.10: ">=0.10"}.get(k.pvalue, str(k.pvalue))
        rows.append(dict(series=series.name, transform=transform, deterministic=deterministic,
                         n_input=len(values), adf_n=a.nobs, adf=a.statistic, adf_p=a.pvalue, adf_lags=a.lags,
                         adf_5pct=a.critical_values["5%"], kpss=k.statistic, kpss_p=k_prob, kpss_lags=k.lags,
                         kpss_5pct=k.critical_values["5%"]))
    return rows


def equilibrium(price, cost):
    """Keep the signed residual and test it against cointegration critical values."""
    if not price.index.equals(cost.index) or price.isna().any() or cost.isna().any():
        raise ValueError("Mismatched equilibrium sample")
    model = sm.OLS(price, sm.add_constant(cost)).fit()
    test, probability, critical = coint(price, cost, trend="c", maxlag=MAX_LAG, autolag="bic")
    # Recover the lag selected in coint's no-constant residual regression.
    lag = adfuller(model.resid, regression="n", maxlag=MAX_LAG, autolag="BIC", result_object=True).lags
    stats = dict(price=price.name, cost=cost.name, weeks=len(price), alpha=model.params.iloc[0],
                 slope=model.params.iloc[1], eg=test, eg_p=probability, eg_lags=lag,
                 critical_5pct=critical[1], reject_no_coint=test < critical[1])
    return stats, model.resid


def diagnostics(panel, folder: Path):
    """Save groundwork separately from any future confirmatory output."""
    folder.mkdir(exist_ok=True, parents=True)
    unit = pd.DataFrame([row for name in panel for row in roots(panel[name])])
    unit.to_csv(folder / "unit_roots.csv", index=False)
    results = []
    errors = pd.DataFrame(index=panel.index)
    for fuel, product in (("petrol", "gasoline"), ("diesel", "ulsd")):
        for cost in (product, "brent"):
            row, residual = equilibrium(panel[fuel + "_pretax"], panel[cost])
            results.append(row)
            errors[fuel + "_" + cost] = residual
    pairs = pd.DataFrame(results)
    pairs.to_csv(folder / "cointegration.csv", index=False)
    errors.to_parquet(folder / "equilibrium_errors.parquet")
    return unit, pairs


if __name__ == "__main__":
    series = make_panel()
    unit, pairs = diagnostics(series, REPO_ROOT / "data/processed/groundwork")
    print(unit[["series", "transform", "deterministic", "adf", "adf_5pct", "kpss", "kpss_5pct"]]
          .round(3).to_string(index=False))
    print(pairs.round(5).to_string(index=False))
