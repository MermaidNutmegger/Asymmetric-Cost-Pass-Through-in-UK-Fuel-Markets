"""Least-squares break dating and a second-break diagnostic.

The Gregory-Hansen statistic in rf.breaks remains the cointegration test. Here the
regime split is dated by the minimum sum of squared residuals over the same cuts.
"""
import numpy as np
import pandas as pd

MODELS = ("C", "C/S")


def cuts(n: int, trim: float = 0.15) -> range:
    """Admissible first-post-break rows. Identical to rf.breaks.search."""
    if not 0 < trim < 0.5 or n < 10:
        raise ValueError("Invalid trimming or sample")
    return range(int(trim * n), int((1 - trim) * n) + 1)


def _design(cost: np.ndarray, shifts: list[int], model: str) -> np.ndarray:
    """Constant, cost, a step at each shift and, for C/S, step times cost."""
    if model not in MODELS:
        raise ValueError("Model must be C or C/S")
    t = np.arange(len(cost))
    cols = [np.ones(len(cost)), cost]
    for k in shifts:
        step = (t >= k).astype(float)
        cols.append(step)
        if model == "C/S":
            cols.append(step * cost)
    return np.column_stack(cols)


def fit(price: np.ndarray, cost: np.ndarray, shifts: list[int], model: str = "C"):
    """Return coefficients, residuals and SSR. Fail on a rank-deficient design."""
    x = _design(cost, shifts, model)
    beta, _, rank, _ = np.linalg.lstsq(x, price, rcond=None)
    if rank != x.shape[1]:
        raise ValueError("Singular break regression")
    resid = price - x @ beta
    return beta, resid, float(resid @ resid)


def _check(price: pd.Series, cost: pd.Series):
    if not price.index.equals(cost.index) or price.isna().any() or cost.isna().any():
        raise ValueError("Unmatched or incomplete series")
    return price.to_numpy(dtype=float), cost.to_numpy(dtype=float)


def profile(price: pd.Series, cost: pd.Series, model: str = "C", trim: float = 0.15) -> pd.DataFrame:
    """SSR for every admissible cut. 'cut' is the first row of the later regime."""
    y, x = _check(price, cost)
    rows = [dict(cut=k, first_post=price.index[k], ssr=fit(y, x, [k], model)[2])
            for k in cuts(len(y), trim)]
    return pd.DataFrame(rows)


def estimate(price: pd.Series, cost: pd.Series, model: str = "C", trim: float = 0.15) -> dict:
    """Least-squares break date. np.argmin returns the earliest cut on ties."""
    prof = profile(price, cost, model, trim)
    best = int(np.argmin(prof.ssr.to_numpy()))
    k = int(prof.cut.iloc[best])
    y, x = _check(price, cost)
    beta, resid, ssr = fit(y, x, [k], model)
    return dict(model=model, cut=k, first_post=price.index[k], ssr=ssr, beta=beta,
                residuals=pd.Series(resid, index=price.index, name="u"))


def bic(ssr: float, n: int, k: int) -> float:
    """Gaussian BIC up to a constant: n log(SSR/n) + k log n."""
    return n * np.log(ssr / n) + k * np.log(n)


def second_break(price: pd.Series, cost: pd.Series, first_cut: int, model: str = "C",
                 trim: float = 0.15) -> dict:
    """Sequential diagnostic (A4): best second shift given the first, compared by BIC.

    Respect the first search’s floored boundary. Require ceil(trim*n) for the additional split. This is not a formal test:
    sequential tests in cointegrated regressions need dedicated critical values.
    """
    y, x = _check(price, cost)
    n = len(y)
    h = int(np.ceil(trim * n))
    if first_cut not in cuts(n, trim):
        raise ValueError("First cut outside the trimmed range")
    one = fit(y, x, [first_cut], model)[2]
    per_break = 2 if model == "C/S" else 1
    best = None
    for k in range(h, n - h + 1):
        if abs(k - first_cut) < h:
            continue
        ssr = fit(y, x, sorted([first_cut, k]), model)[2]
        if best is None or ssr < best[1]:
            best = (k, ssr)
    if best is None:
        raise ValueError("No admissible second break")
    base = 2
    b1 = bic(one, n, base + per_break)
    b2 = bic(best[1], n, base + 2 * per_break)
    return dict(model=model, first_cut=first_cut, second_cut=best[0],
                second_first_post=price.index[best[0]], ssr_one=one, ssr_two=best[1],
                bic_one=b1, bic_two=b2, prefers_two=bool(b2 < b1))


def second_break_calibrated(price: pd.Series, cost: pd.Series, model: str = "C", draws: int = 199,
                            seed: int = 20261212, trim: float = 0.15) -> dict:
    """A4 with a dependence-aware reference. Raw BIC over-selects breaks when errors persist.

    Fits the one-break model, approximates its residuals by an AR(1), simulates prices from
    the one-break fit plus AR(1) errors (costs held fixed), and re-runs the whole procedure.
    The share of simulated BIC gains at least as large as the observed gain is reported.
    This is a parametric diagnostic, not a formal sequential test.
    """
    first = estimate(price, cost, model, trim)
    u = first["residuals"].to_numpy()
    rho = float(np.corrcoef(u[1:], u[:-1])[0, 1])
    sd = float((u[1:] - rho * u[:-1]).std())
    fitted = price.to_numpy(dtype=float) - u
    observed = second_break(price, cost, first["cut"], model, trim)
    gain = observed["bic_one"] - observed["bic_two"]
    rng = np.random.default_rng(seed)
    gains = np.empty(draws)
    for b in range(draws):
        shocks = rng.normal(scale=sd, size=len(u))
        e = np.empty(len(u))
        e[0] = u[0]
        for t in range(1, len(u)):
            e[t] = rho * e[t - 1] + shocks[t]
        sim = pd.Series(fitted + e, price.index)
        k = estimate(sim, cost, model, trim)["cut"]
        d = second_break(sim, cost, k, model, trim)
        gains[b] = d["bic_one"] - d["bic_two"]
    return dict(observed, ar1=rho, bic_gain=gain, null_prefers_two=float((gains > 0).mean()),
                null_gain_median=float(np.median(gains)), null_gain_95=float(np.percentile(gains, 95)),
                share_null_at_least_observed=float((gains >= gain).mean()), draws=draws)
