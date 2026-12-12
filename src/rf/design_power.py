"""Pre-registration design sensitivity. No station outcomes or fitted asymmetries.

Simulate the noise of a daily high-minus-low competition contrast on the archived
calendar. This cannot replace the panel power calculation after registration.
"""
import numpy as np
import pandas as pd

from rf.costs import LITRES_PER_US_GALLON, PENCE_PER_POUND
from rf.national import PRODUCTS, read_eia, raw_file, read_fx
from rf.provenance import REPO_ROOT

# Design values only. See docs/ANALYSIS_PLAN.md for family and noise assumptions.
DRAWS = 1999
SEED = 20261212
FAMILY_SIZE = 14
HORIZON = 14


def design(changes, horizon=HORIZON):
    """Signed distributed lags. The coefficient sum difference scales a 10p shock."""
    x = pd.DataFrame({"rise": changes.clip(lower=0), "fall": changes.clip(upper=0)})
    parts = [x.shift(lag).add_suffix(f"_{lag}") for lag in range(horizon)]
    return pd.concat(parts, axis=1).dropna()


def simulate(changes, rho, seed=SEED, *, horizon=HORIZON):
    """Known-noise Gaussian scenario in pence, conditional on observed daily shocks."""
    factors = design(changes, horizon)
    matrix = np.column_stack([np.ones(len(factors)), factors])
    if np.linalg.matrix_rank(matrix) != matrix.shape[1]:
        raise ValueError("Insufficient independent price variation")
    contrast = np.r_[0, np.tile([10, -10], horizon)]
    weights = contrast @ np.linalg.pinv(matrix)
    # AR(1) with unit marginal SD. Other noise scales multiply the MDE linearly.
    rng = np.random.default_rng(seed)
    noise = rng.normal(size=(len(weights), DRAWS))
    for day in range(1, len(weights)):
        noise[day] = rho * noise[day-1] + np.sqrt(1 - rho**2) * noise[day]
    deviations = weights @ noise
    lag = np.abs(np.subtract.outer(np.arange(len(weights)), np.arange(len(weights))))
    sd = np.sqrt(weights @ (rho ** lag) @ weights)
    from statistics import NormalDist
    cutoff = sd * NormalDist().inv_cdf(1 - .05 / (2 * FAMILY_SIZE))
    lo, hi = 0., 10 * sd
    for _ in range(40):
        midpoint = (lo + hi) / 2
        if np.mean(np.abs(deviations + midpoint) > cutoff) < .8:
            lo = midpoint
        else:
            hi = midpoint
    return hi


def run():
    audit = pd.read_csv(REPO_ROOT / "data/processed/archive_audit.csv")
    days = pd.DatetimeIndex(audit.loc[audit.current_header, "uk_day"].unique()).sort_values()
    if not days.equals(pd.date_range(days.min(), days.max())):
        raise ValueError("Do not bridge gaps")
    # Use the previous calendar day's latest available quotes. Stop at common coverage.
    fx = read_fx(raw_file("fx"))
    rows = []
    for name, (_, title) in PRODUCTS.items():
        prices = read_eia(raw_file(name).read_text(encoding="latin1"), title, "Dollars per Gallon")
        window = days[days <= min(fx.index.max(), prices.index.max()) + pd.Timedelta(days=1)]
        cutoff = window - pd.Timedelta(days=1)
        cost = prices.reindex(cutoff, method="ffill") / fx.reindex(cutoff, method="ffill")
        delta = (cost * PENCE_PER_POUND / LITRES_PER_US_GALLON).diff()
        delta.index = window
        for horizon in (7, HORIZON, 21):
            for rho in (0., .5):
                rows.append(dict(product=name, start=window.min(), end=window.max(),
                                 rises=(delta > 0).sum(), falls=(delta < 0).sum(),
                                 horizon=horizon, design_days=len(design(delta, horizon)), rho=rho,
                                 mde_if_sd_1p=simulate(delta, rho, horizon=horizon)))
    report = pd.DataFrame(rows)
    report.to_csv(REPO_ROOT / "data/processed/design_power.csv", index=False)
    print(report.to_string(index=False))
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9, 5), layout="constrained")
    sigma = np.linspace(0, 1, 101)
    for row in report[report.horizon == HORIZON].itertuples():
        ax.plot(sigma, sigma * row.mde_if_sd_1p, linestyle="--" if row.rho else "-",
                color="#00665f" if row.product == "gasoline" else "#b45309",
                label=f"{row.product.upper()}, autocorrelation {row.rho:g}")
    ax.axhline(1, color="#475569", lw=1, label="1p target")
    ax.set(xlabel="Assumed daily noise in high minus low rivalry prices (p/litre)",
           ylabel="Detectable gap (p/litre per 10p shock)",
           title="14-day response · simulated 80% power on the 2026 cost calendar",
           xlim=(0, 1), ylim=(0, None))
    ax.legend(frameon=False)
    fig.savefig(REPO_ROOT / "data/processed/design_power.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    run()
