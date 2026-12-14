"""Asymmetric ECM, A_H responses and the recursive bootstrap.

Implements the national equation in docs/ANALYSIS_PLAN.md:

    dp_t = alpha + psi dD_t + sum_{i=0..q} (b+_i dc+_{t-i} + b-_i dc-_{t-i})
           + sum_{j=1..r} g_j dp_{t-j} + th+ u+_{t-1} + th- u-_{t-1} + e_t

with u = price minus the fitted long-run relation (positive means above equilibrium),
x+ = max(x, 0) and x- = min(x, 0). Nothing here runs on real data before prereg-v1.
"""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.diagnostic import acorr_breusch_godfrey

from rf.validation import breaks_ls, config


@dataclass(frozen=True)
class LongRun:
    """price = a + b cost + delta D + lam D cost, with D_t = 1 from row `cut` onwards."""
    a: float
    b: float
    delta: float = 0.0
    lam: float = 0.0
    cut: int | None = None

    cut2: int | None = None
    delta2: float = 0.0
    lam2: float = 0.0

    @property
    def cuts(self):
        return tuple(k for k in (self.cut, self.cut2) if k is not None)

    def regime(self, n: int) -> np.ndarray:
        if self.cut is None:
            return np.zeros(n)
        if self.cut2 is not None:
            return (np.arange(n)[:, None] >= self.cuts).astype(float)
        return (np.arange(n) >= self.cut).astype(float)

    def equilibrium(self, cost: np.ndarray, d: np.ndarray) -> np.ndarray:
        if self.cut2 is not None:
            return self.a + self.b * cost + d @ [self.delta, self.delta2] + cost * (d @ [self.lam, self.lam2])
        return self.a + self.b * cost + self.delta * d + self.lam * d * cost

    @property
    def slope_post(self) -> float:
        """Long-run slope in the regime the dynamics are evaluated in."""
        return self.b + (self.lam if self.cut is not None else 0.0) + self.lam2


def long_run(price, cost, *, model: str = "C", cut="estimate", trim: float = 0.15):
    """First stage. cut: 'estimate' (least squares, A2), an integer row, or None (stable)."""
    y = np.asarray(price, dtype=float)
    x = np.asarray(cost, dtype=float)
    if len(y) != len(x) or not (np.isfinite(y).all() and np.isfinite(x).all()):
        raise ValueError("Unmatched or non-finite series")
    if isinstance(cut, tuple):
        if len(cut) != 2 or not 0 < cut[0] < cut[1] < len(y):
            raise ValueError("Invalid two-break dates")
        beta, resid, _ = breaks_ls.fit(y, x, list(cut), model)
        if model == "C":
            return LongRun(*beta[:3], 0., *cut, beta[3]), resid
        return LongRun(*beta[:4], *cut, *beta[4:]), resid
    if cut is None:
        beta, resid, _ = breaks_ls.fit(y, x, [], model)
        return LongRun(beta[0], beta[1]), resid
    if isinstance(cut, str):
        if cut != "estimate":
            raise ValueError("cut must be 'estimate', an integer or None")
        idx = pd.RangeIndex(len(y))
        cut = breaks_ls.select_cut(pd.Series(y, idx), pd.Series(x, idx), model, trim)
    beta, resid, _ = breaks_ls.fit(y, x, [int(cut)], model)
    lam = beta[3] if model == "C/S" else 0.0
    return LongRun(beta[0], beta[1], beta[2], lam, int(cut)), resid


def long_run_onestep(price, cost, d, q: int, r: int, model: str = "C"):
    """A8: long-run slope from a one-step (unrestricted) ECM, then level terms with that slope.

    Regress dp_t on the short-run terms (q, r lags, pulse) plus p_{t-1}, c_{t-1} and, with
    a break, D_{t-1} (and D_{t-1} c_{t-1} for C/S). The slope is -eta/phi. The intercept and
    level shift are then fitted with the slope fixed. Unlike the static first stage, the
    slope incorporates dynamics. Its finite-sample behaviour still requires calibration.
    """
    p = np.asarray(price, dtype=float)
    c = np.asarray(cost, dtype=float)
    dd = None if d is None else np.asarray(d, dtype=float)
    y, x, rows = design(p, c, np.zeros(len(p)), q, r, dd)
    x = x[:, :-2]
    steps = np.empty((len(p), 0)) if dd is None else dd.reshape(len(p), -1)
    levels = [p[rows - 1], c[rows - 1]]
    for step in steps.T:
        levels.append(step[rows - 1])
        if model == "C/S":
            levels.append(step[rows - 1] * c[rows - 1])
    z = np.column_stack([x] + levels)
    beta, _, rank, _ = np.linalg.lstsq(z, y, rcond=None)
    if rank != z.shape[1]:
        raise ValueError("Singular one-step ECM")
    k = x.shape[1]
    phi, eta = beta[k], beta[k + 1]
    if not phi < 0:
        raise ValueError("No equilibrium correction in the one-step ECM")
    slope = -eta / phi
    shifts = -beta[k + 3::2] / phi if model == "C/S" else np.zeros(steps.shape[1])
    target = p - slope * c - (steps @ shifts) * c
    terms = np.column_stack([np.ones(len(p)), steps])
    level = np.linalg.lstsq(terms, target, rcond=None)[0]
    a, delta = level[0], (level[1] if dd is not None else 0.0)
    if len(shifts) == 2:
        return a, slope, level[1:], shifts, target - terms @ level
    return a, slope, delta, shifts[0] if len(shifts) else 0., target - terms @ level


def names(q: int, r: int, pulse: bool) -> list[str]:
    return (["const"] + (["pulse", "pulse2"] if pulse == 2 else ["pulse"] if pulse else []) + [f"dcp_{i}" for i in range(q + 1)]
            + [f"dcn_{i}" for i in range(q + 1)] + [f"dp_{j}" for j in range(1, r + 1)]
            + ["u_pos", "u_neg"])


def _diffs(values: np.ndarray) -> np.ndarray:
    out = np.empty_like(values, dtype=float)
    out[0] = 0.0
    out[1:] = np.diff(values, axis=0)
    return out


def _row(t, dp, dc, dd, u_prev, q, r, pulse, tau: float = 0.0) -> np.ndarray:
    """One regressor row in `names` order. Uses information dated t or earlier only.

    The equilibrium term is split around tau (0 in the official plan, estimated under A6).
    """
    parts = [1.0]
    if pulse:
        parts.extend(np.atleast_1d(dd[t]))
    parts += [max(dc[t - i], 0.0) if t - i >= 1 else 0.0 for i in range(q + 1)]
    parts += [min(dc[t - i], 0.0) if t - i >= 1 else 0.0 for i in range(q + 1)]
    parts += [dp[t - j] if t - j >= 1 else 0.0 for j in range(1, r + 1)]
    parts += [max(u_prev - tau, 0.0), min(u_prev - tau, 0.0)]
    return np.array(parts)


def design(price, cost, u, q: int, r: int, d=None, start: int | None = None, tau: float = 0.0):
    """Response, regressors and row numbers. Rows begin at 1 + max(q, r) unless later.

    Vectorised; tests check it equals stacking `_row`, which the recursion uses.
    """
    p = np.asarray(price, dtype=float)
    c = np.asarray(cost, dtype=float)
    u = np.asarray(u, dtype=float)
    first = 1 + max(q, r)
    start = first if start is None else start
    if start < first or start >= len(p):
        raise ValueError("Start row leaves lags undefined or no observations")
    dp, dc = _diffs(p), _diffs(c)
    rows = np.arange(start, len(p))
    cols = [np.ones(len(rows))]
    if d is not None:
        cols.extend(_diffs(step)[rows] for step in np.asarray(d, dtype=float).reshape(len(p), -1).T)
    cols += [np.maximum(dc[rows - i], 0.0) for i in range(q + 1)]
    cols += [np.minimum(dc[rows - i], 0.0) for i in range(q + 1)]
    cols += [dp[rows - j] for j in range(1, r + 1)]
    lagged = u[rows - 1] - tau
    cols += [np.maximum(lagged, 0.0), np.minimum(lagged, 0.0)]
    return dp[rows], np.column_stack(cols), rows


def select_lags(price, cost, u, d, q_max: int, r_max: int) -> tuple[int, int]:
    """QR preserves every submodel's residual norm on the shared BIC rows.

    Remove the orthogonal factor once. For each cost order, put all fixed
    regressors before the nested price lags. The remaining squared components
    of the rotated response give SSR for each price order. Revert to OLS for
    rank problems, near-perfect fits or effectively tied BICs.
    """
    def original():
        return select_lags_reference(price, cost, u, d, q_max, r_max)

    y, x, _ = design(price, cost, u, q_max, r_max, d)
    n, cols = x.shape
    if n <= cols or r_max < 1:
        return original()
    reduced = np.linalg.qr(np.column_stack((x, y)), mode="r")
    if np.linalg.cond(reduced) > 1e7:
        return original()
    width = q_max + 1
    offset = cols - r_max - 2 - 2 * width
    ranked = []
    for q in range(width):
        order = [*range(offset + q + 1), *range(offset + width, offset + width + q + 1),
                 cols - 2, cols - 1, *range(cols - 2 - r_max, cols - 2), cols]
        rotated = np.linalg.qr(reduced[:, order], mode="r")
        ssr = np.cumsum(rotated[::-1, -1] ** 2)
        for r in range(1, r_max + 1):
            rss = ssr[r_max - r]
            if rss <= 1e-12 * ssr[-1]:
                return original()
            k = len(order) - 1 - r_max + r
            ranked.append((n * np.log(rss/n) + k * np.log(n), q + r, q, r))
    ranked.sort()
    if len(ranked) > 1 and ranked[1][0] - ranked[0][0] < 1e-6:
        return original()
    return ranked[0][2:]


def select_lags_reference(price, cost, u, d, q_max: int, r_max: int) -> tuple[int, int]:
    """BIC over q = 0..q_max and r = 1..r_max on common rows; ties to fewer total lags, then q."""
    start = 1 + max(q_max, r_max)
    best = None
    for q in range(q_max + 1):
        for r in range(1, r_max + 1):
            y, x, _ = design(price, cost, u, q, r, d, start=start)
            key = (sm.OLS(y, x).fit().bic, q + r, q)
            if best is None or key < best[0]:
                best = (key, q, r)
    return best[1], best[2]


def threshold_reference(y, x, lagged_u, grid: int = 141, trim: float = 0.15,
                        *, groups=None, min_share=None) -> float:
    """A6: Chan-type grid search for the split point that minimises second-stage SSR.

    Candidates are quantiles of the lagged residual between trim and 1 - trim. Under
    symmetry the threshold is not identified, so inference uses the bootstrap.
    """
    best = None
    for tau in np.quantile(lagged_u, np.linspace(trim, 1 - trim, grid)):
        if groups is not None and any(
            not len(g) or min(np.mean(g > tau), np.mean(g < tau)) < min_share
            for g in groups
        ):
            continue
        z = x.copy()
        z[:, -2] = np.maximum(lagged_u - tau, 0.0)
        z[:, -1] = np.minimum(lagged_u - tau, 0.0)
        beta, _, rank, _ = np.linalg.lstsq(z, y, rcond=None)
        if rank != z.shape[1]:
            continue
        ssr = float(((y - z @ beta) ** 2).sum())
        if best is None or ssr < best[0]:
            best = (ssr, float(tau))
    if best is None:
        raise ValueError("No admissible threshold")
    return best[1]


def estimate_threshold(y, x, lagged_u, grid: int = 141, trim: float = 0.15,
                       *, groups=None, min_share=None) -> float:
    """Exhaustive hinge search using the Frisch–Waugh–Lovell identity.

    With an intercept the two split columns span u and max(u-tau, 0).
    Project the unchanged controls and u out once. Rank by the additional
    explained sum of squares, then use the original design for the final fit.
    """
    def original():
        return threshold_reference(y, x, lagged_u, grid, trim, groups=groups, min_share=min_share)

    if not np.all(x[:, 0] == 1.) or len(y) <= x.shape[1]:
        return original()
    candidates = np.quantile(lagged_u, np.linspace(trim, 1-trim, grid))
    if groups is not None:
        for g in groups:
            if not len(g):
                raise ValueError("No admissible threshold")
            ordered = np.sort(g)
            below = np.searchsorted(ordered, candidates, side="left")
            above = len(g) - np.searchsorted(ordered, candidates, side="right")
            candidates = candidates[np.minimum(below, above)/len(g) >= min_share]
    if not len(candidates):
        raise ValueError("No admissible threshold")
    controls = np.column_stack((x[:, :-2], lagged_u))
    basis, triangular = np.linalg.qr(controls, mode="reduced")
    if np.linalg.cond(triangular) > 1e6:
        return original()
    residual = y - basis @ (basis.T @ y)
    total = residual @ residual
    if total <= 1e-12 * (y @ y):
        return original()
    hinge = np.maximum(lagged_u[:, None] - candidates, 0.)
    hinge -= basis @ (basis.T @ hinge)
    ss = np.einsum("ij,ij->j", hinge, hinge)
    if np.min(ss) <= 1e-10 * (lagged_u @ lagged_u):
        return original()
    gain = (residual @ hinge)**2 / ss
    order = np.argsort(-gain)
    if (not np.isfinite(gain).all() or total - gain[order[0]] <= 1e-10 * total
            or (len(order) > 1 and gain[order[0]] - gain[order[1]] <= 1e-7 * total)):
        return original()
    return float(candidates[order[0]])


def wald(params: np.ndarray, cov: np.ndarray, restrictions: np.ndarray) -> dict:
    """Chi-squared Wald test of R params = 0 with the supplied (HAC) covariance."""
    r = np.atleast_2d(restrictions)
    gap = r @ params
    stat = float(gap @ np.linalg.solve(r @ cov @ r.T, gap))
    return dict(statistic=stat, df=r.shape[0], p=float(stats.chi2.sf(stat, r.shape[0])))


@dataclass
class ECMFit:
    long_run: LongRun
    q: int
    r: int
    names: list[str]
    params: np.ndarray
    cov: np.ndarray
    resid: np.ndarray
    rows: np.ndarray
    u: np.ndarray
    bg_path: list[dict] = field(default_factory=list)
    complete: bool = True
    tau: float = 0.0
    differences: bool = False

    def coef(self) -> dict:
        return dict(zip(self.names, self.params))

    def _vector(self, weights: dict) -> np.ndarray:
        v = np.zeros(len(self.names))
        for name, w in weights.items():
            v[self.names.index(name)] = w
        return v

    def restriction(self, label):
        q = self.q
        if label == "H1":
            return np.vstack([self._vector({f"dcp_{i}": 1, f"dcn_{i}": -1}) for i in range(q + 1)])
        if label == "H2":
            return self.restriction("H1").sum(axis=0, keepdims=True)
        if label == "H3" and not self.differences:
            return self._vector({"u_pos": 1, "u_neg": -1})[None, :]
        raise ValueError("Unavailable restriction")

    def tests(self, min_share: float = 0.20) -> pd.DataFrame:
        """H1 lag by lag (joint), H2 sums, H3 adjustment speeds. H3 obeys the overlap rule."""
        labels = ("H1", "H2") if self.differences else ("H1", "H2", "H3")
        return pd.DataFrame([
            dict(test=h, **wald(self.params, self.cov, self.restriction(h)),
                 available=h != "H3" or overlap(self, min_share)["available"])
            for h in labels])


def choose_breaks(p, c, n, seed):
    rule = n["break_rule"]
    if rule == "stable":
        return None
    if rule == "one":
        return "estimate"
    series = pd.Series(p), pd.Series(c)
    model, trim = n["model"], n["trim"]
    if rule == "select":
        result = breaks_ls.second_break_calibrated(
            *series, model=model, draws=n["calibration_draws"], seed=seed, trim=trim)
        if result["share_null_at_least_observed"] > n["second_share"]:
            return result["first_cut"]
    elif rule == "two":
        first = breaks_ls.select_cut(*series, model, trim)
        result = breaks_ls.second_break(*series, first, model, trim, fast=True)
    else:
        raise ValueError("Unknown break rule")
    return tuple(sorted((result["first_cut"], result["second_cut"])))


def fit_ecm(price, cost, *, model=None, cut="configured", q=None, r=None, bg=True,
            cfg=None, threshold=None, first_stage=None, seed=None,
            fixed_cost_order=False, feasible_split=False) -> ECMFit:
    """Candidate fit. Explicit controls support isolated synthetic unit tests."""
    n = dict((cfg or config.load())["national"])
    if model is not None:
        n["model"] = model
    model = n["model"]
    threshold = n["threshold"] if threshold is None else threshold
    first_stage = n["first_stage"] if first_stage is None else first_stage
    if threshold not in ("zero", "estimate") or first_stage not in (
            "static", "onestep", "unit", "differences"):
        raise ValueError("Unknown estimator")
    if isinstance(price, pd.Series) and isinstance(cost, pd.Series) and not price.index.equals(cost.index):
        raise ValueError("Unmatched indices")
    p, c = np.asarray(price, dtype=float), np.asarray(cost, dtype=float)
    if p.ndim != 1 or p.shape != c.shape or not (np.isfinite(p).all() and np.isfinite(c).all()):
        raise ValueError("Unmatched or non-finite series")
    differences = first_stage == "differences"
    if feasible_split and threshold != "estimate":
        raise ValueError("Feasible search requires an estimated threshold")
    if fixed_cost_order and (differences or q is not None or r is not None):
        raise ValueError("Fixed cost order requires an adaptive ECM price lag")
    if differences:
        if threshold != "zero":
            raise ValueError("No threshold in differences")
        # Zero equilibrium coefficients in the common response and recursion routines.
        lr, u, d = LongRun(0., 0.), np.zeros_like(p), None
        q, r = max(8, n["q_max"]), max(8, n["r_max"])
    else:
        if cut == "configured":
            cut = choose_breaks(p, c, n, n["seed"] if seed is None else seed)
        lr, u = long_run(p, c, model=model, cut=cut, trim=n["trim"])
        d = lr.regime(len(p)) if lr.cut is not None else None
        if first_stage == "onestep":
            a, slope, delta, lam, u = long_run_onestep(p, c, d, n["q_max"], n["r_max"], model)
            if lr.cut2 is None:
                lr = LongRun(a, slope, delta, lam, lr.cut)
            else:
                lr = LongRun(a, slope, delta[0], lam[0], *lr.cuts, delta[1], lam[1])
        elif first_stage == "unit":
            if model != "C":
                raise ValueError("Unit slope requires level shifts only")
            terms = np.column_stack([np.ones(len(p))] + ([] if d is None else [d]))
            beta = np.linalg.lstsq(terms, p - c, rcond=None)[0]
            u = p - c - terms @ beta
            lr = LongRun(beta[0], 1., beta[1] if lr.cuts else 0., 0.,
                         lr.cut, lr.cut2, beta[2] if lr.cut2 else 0.)
    if fixed_cost_order:
        q = n["q_max"]
        def score(order):
            y0, x0, _ = design(p, c, u, q, order, d, start=1 + max(q, n["r_max"]))
            return sm.OLS(y0, x0).fit().bic
        r = min(range(1, n["r_max"] + 1), key=score)
    elif q is None or r is None:
        q, r = select_lags(p, c, u, d, n["q_max"], n["r_max"])
    path = []
    while True:
        tau = 0.0
        if threshold == "estimate":
            y0, x0, rows0 = design(p, c, u, q, r, d)
            groups = None
            if feasible_split:
                regimes = np.searchsorted(lr.cuts, rows0 - 1, side="right")
                groups = [u[rows0[regimes == j] - 1] for j in range(len(lr.cuts) + 1)]
            tau = estimate_threshold(y0, x0, u[rows0 - 1], trim=n["trim"],
                                     groups=groups, min_share=n["min_regime_share"])
        y, x, rows = design(p, c, u, q, r, d, tau=tau)
        if differences:
            x = x[:, :-2]
        ols = sm.OLS(y, x).fit()
        if np.linalg.matrix_rank(x) != x.shape[1]:
            raise ValueError("Singular ECM design")
        if not bg:
            complete = True
            break
        pvals = {k: float(acorr_breusch_godfrey(ols, nlags=k, result_object=True).lmpval)
                 for k in n["bg_lags"]}
        if not np.isfinite(list(pvals.values())).all():
            raise ValueError("Invalid serial correlation diagnostic")
        path.append(dict(q=q, r=r, **{f"bg_p_{k}": v for k, v in pvals.items()}))
        complete = min(pvals.values()) >= n["bg_alpha"]
        if complete or r >= n["r_max"]:
            break
        r += 1
    hac = ols.get_robustcov_results(cov_type="HAC", maxlags=n["hac_lags"])
    params, cov = np.asarray(ols.params), np.asarray(hac.cov_params())
    if differences:
        params, cov = np.pad(params, (0, 2)), np.pad(cov, ((0, 2), (0, 2)))
    return ECMFit(lr, q, r, names(q, r, len(lr.cuts)), params,
                  cov, np.asarray(ols.resid), rows, u, path, complete, tau, differences)


def overlap(fit: ECMFit, min_share: float = 0.20) -> dict:
    """Official H3 rule: at least min_share strictly positive and negative lagged errors per regime."""
    lagged = fit.u[fit.rows - 1] - fit.tau
    groups = np.searchsorted(fit.long_run.cuts, fit.rows - 1, side="right")
    labels = {0: ["all"], 1: ["before", "after"], 2: ["before", "middle", "after"]}
    regimes = {key: groups == i for i, key in enumerate(labels[len(fit.long_run.cuts)])}
    if any(not mask.any() for mask in regimes.values()):
        return dict(shares={}, available=False)
    shares = {k: (float((lagged[m] > 0).mean()), float((lagged[m] < 0).mean()))
              for k, m in regimes.items()}
    ok = all(pos >= min_share and neg >= min_share for pos, neg in shares.values())
    return dict(shares=shares, available=ok)


def response_paths(coef: dict, q: int, r: int, slope: float, horizon: int, shock: float,
                   tau: float = 0.0) -> pd.DataFrame:
    """Signed pre-tax responses to permanent +shock and -shock cost steps (A1).

    Starts at the split point (equilibrium, u = tau) with zero lagged changes, holds the
    regime fixed (no pulse), week 1 contains the impact, and subtracts a zero-shock path
    so the intercept's drift is not counted as a response.
    """
    bp = [coef[f"dcp_{i}"] for i in range(q + 1)]
    bn = [coef[f"dcn_{i}"] for i in range(q + 1)]
    g = [coef[f"dp_{j}"] for j in range(1, r + 1)]
    alpha, tp, tn = coef["const"], coef["u_pos"], coef["u_neg"]

    def path(step):
        level, u_prev = 0.0, tau
        dc_hist, dp_hist, out = [0.0] * (q + 1), [0.0] * r, []
        for h in range(1, horizon + 1):
            dc_now = step if h == 1 else 0.0
            dc_hist = [dc_now] + dc_hist[:q]
            change = (alpha + sum(b * max(x, 0.0) for b, x in zip(bp, dc_hist))
                      + sum(b * min(x, 0.0) for b, x in zip(bn, dc_hist))
                      + sum(a * x for a, x in zip(g, dp_hist))
                      + tp * max(u_prev - tau, 0.0) + tn * min(u_prev - tau, 0.0))
            level += change
            dp_hist = ([change] + dp_hist)[:r]
            u_prev = u_prev + change - slope * dc_now   # equilibrium moves by slope * cost change
            out.append(level)
        return np.array(out)

    base = path(0.0)
    rise, fall = path(shock) - base, path(-shock) - base
    return pd.DataFrame({"week": np.arange(1, horizon + 1), "rise": rise, "fall": fall,
                         "gap": rise + fall})


def area(coef: dict, q: int, r: int, slope: float, horizon: int, shock: float, tau: float = 0.0) -> float:
    """A_H = sum over weeks of (R+ + R-): signed pence-weeks per litre per paired experiment (A1)."""
    return float(response_paths(coef, q, r, slope, horizon, shock, tau).gap.sum())


def fit_area(fit: ECMFit, horizon: int, shock: float) -> float:
    return area(fit.coef(), fit.q, fit.r, fit.long_run.slope_post, horizon, shock, fit.tau)


def area_delta_reference(fit: ECMFit, horizon: int, shock: float, step: float = 1e-6) -> dict:
    """A_H with a delta-method standard error from the HAC covariance (A7).

    Central differences in every short-run parameter except the pulse, which does
    not enter the responses. The long-run slope and the split point are treated as
    fixed: this approximation omits first-stage and split-point uncertainty.
    Candidate studentisation scale. Test its coverage on synthetic prices.
    """
    coef = fit.coef()
    slope = fit.long_run.slope_post
    value = area(coef, fit.q, fit.r, slope, horizon, shock, fit.tau)
    grad = np.zeros(len(fit.names))
    for k, name in enumerate(fit.names):
        if name.startswith("pulse"):
            continue
        h = step * max(1.0, abs(coef[name]))
        up, down = dict(coef), dict(coef)
        up[name] += h
        down[name] -= h
        grad[k] = (area(up, fit.q, fit.r, slope, horizon, shock, fit.tau)
                   - area(down, fit.q, fit.r, slope, horizon, shock, fit.tau)) / (2 * h)
    se = float(np.sqrt(grad @ fit.cov @ grad))
    return dict(area=value, se=se, z=value / se if se > 0 else np.nan, gradient=grad)


def area_delta(fit: ECMFit, horizon: int, shock: float, step: float = 1e-6) -> dict:
    """Batch the same central differences as area_delta_reference.

    Each row is an independent parameter vector. Columns are no shock, rise
    and fall. Keep the reference addition order and re-evaluate the error sign
    on every path, including perturbations that cross the split.
    """
    if shock <= 0 or horizon < 1 or step <= 0:
        raise ValueError("Positive shock, horizon and derivative step required")
    active = [i for i, name in enumerate(fit.names) if not name.startswith("pulse")]
    delta = step * np.maximum(1., np.abs(fit.params[active]))
    k = len(active)
    params = np.tile(fit.params, (1 + 2*k, 1))
    offsets = np.arange(1, k + 1)
    params[offsets, active] += delta
    params[offsets+k, active] -= delta
    coef = dict(zip(fit.names, params.T[:, :, None]))
    level = np.zeros((len(params), 3))
    previous = np.full_like(level, fit.tau)
    increments = []
    gaps = np.empty((len(params), horizon))
    shift = fit.long_run.slope_post * np.array([0., shock, -shock])
    for t in range(horizon):
        # The permanent step has only one nonzero cost change, at impact.
        change = np.broadcast_to(coef["const"], level.shape).copy()
        if t <= fit.q:
            change[:, 1:2] += coef[f"dcp_{t}"] * shock
            change[:, 2:3] += coef[f"dcn_{t}"] * -shock
        if t:
            change += sum(coef[f"dp_{j}"] * increments[-j]
                          for j in range(1, min(fit.r, t)+1))
        error = previous - fit.tau
        change += coef["u_pos"] * np.maximum(error, 0.)
        change += coef["u_neg"] * np.minimum(error, 0.)
        level += change
        previous += change
        if t == 0:
            previous -= shift
        increments.append(change)
        gaps[:, t] = (level[:, 1] - level[:, 0]) + (level[:, 2] - level[:, 0])
    areas = gaps.sum(axis=1)
    value = float(areas[0])
    grad = np.zeros(len(fit.names))
    grad[active] = (areas[offsets] - areas[offsets+k]) / (2*delta)
    se = float(np.sqrt(grad @ fit.cov @ grad))
    return dict(area=value, se=se, z=value / se if se > 0 else np.nan, gradient=grad)


def recurse_reference(params: np.ndarray, q: int, r: int, lr: LongRun, cost, eps, p_init, start: int,
                      tau: float = 0.0) -> np.ndarray:
    """Generate prices from `start` with the fitted ECM, observed costs and given shocks."""
    c = np.asarray(cost, dtype=float)
    n = len(c)
    d = lr.regime(n)
    pulse = lr.cut is not None
    eq = lr.equilibrium(c, d)
    dc, dd = _diffs(c), _diffs(d)
    p = np.empty(n)
    p[:start] = np.asarray(p_init, dtype=float)[:start]
    dp = np.zeros(n)
    dp[1:start] = np.diff(p[:start])
    for t in range(start, n):
        x = _row(t, dp, dc, dd if pulse else None, p[t - 1] - eq[t - 1], q, r, pulse, tau)
        dp[t] = x @ params + eps[t]
        p[t] = p[t - 1] + dp[t]
    return p


def recurse(params: np.ndarray, q: int, r: int, lr: LongRun, cost, eps, p_init, start: int,
            tau: float = 0.0) -> np.ndarray:
    """Build the predetermined columns once. Preserve each full row's dot product."""
    c = np.asarray(cost, dtype=float)
    n = len(c)
    if not 1 <= start <= n:
        raise ValueError("Missing initial price history")
    regimes = lr.regime(n)
    eq = lr.equilibrium(c, regimes)
    dc = _diffs(c)
    cols = 1 + len(lr.cuts)
    design_rows = np.zeros((n, cols + 2*(q+1) + r + 2))
    design_rows[:, 0] = 1.
    if lr.cuts:
        design_rows[:, 1:cols] = _diffs(regimes).reshape(n, -1)
    for i in range(min(q + 1, n)):
        design_rows[i:, cols+i] = np.maximum(dc[:n-i], 0.)
        design_rows[i:, cols+q+1+i] = np.minimum(dc[:n-i], 0.)
    p = np.empty(n)
    p[:start] = np.asarray(p_init, dtype=float)[:start]
    # Zero padding supplies missing price changes when simulation starts at week one.
    history = np.zeros(n+r)
    history[r+1:r+start] = np.diff(p[:start])
    for t in range(start, n):
        x = design_rows[t]
        x[-2-r:-2] = history[t:t+r][::-1]
        error = p[t-1] - eq[t-1] - tau
        x[-2] = max(error, 0.)
        x[-1] = min(error, 0.)
        history[t+r] = x @ params + eps[t]
        p[t] = p[t-1] + history[t+r]
    return p


def simulate(n: int, *, lr: LongRun, coef: dict, q: int, r: int, cost_sd: float = 2.0,
             eps_sd: float = 1.0, seed: int = 0, start_cost: float = 100.0):
    """Synthetic data with a known ECM, for tests only. Returns weekly price and cost series."""
    rng = np.random.default_rng(seed)
    cost = start_cost + np.cumsum(rng.normal(scale=cost_sd, size=n))
    eps = rng.normal(scale=eps_sd, size=n)
    params = np.array([coef[k] for k in names(q, r, len(lr.cuts))])
    d = lr.regime(n)
    p0 = lr.equilibrium(cost[:1], d[:1])
    price = recurse(params, q, r, lr, cost, eps, p0, start=1)
    idx = pd.date_range("2006-06-26", periods=n, freq="W-MON")
    return pd.Series(price, idx, name="price"), pd.Series(cost, idx, name="cost")


def _blocks(pool: np.ndarray, size: int, length: int, rng) -> np.ndarray:
    """Overlapping (moving) blocks drawn from one regime's centred residuals."""
    if len(pool) < length:
        raise ValueError("Regime shorter than one block")
    starts = rng.integers(0, len(pool) - length + 1, size=int(np.ceil(size / length)))
    return pool[starts[:, None] + np.arange(length)].ravel()[:size]
