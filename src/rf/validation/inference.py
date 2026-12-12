"""Candidate resampling procedures for synthetic validation only."""
from dataclasses import replace

import numpy as np
from scipy.linalg import null_space
from scipy.stats import chi2
from statsmodels.stats.multitest import multipletests

from . import config, ecm


def restrict(fit, price, cost, hypothesis):
    """Refit conditional on just one null, leaving the other channels free."""
    d = fit.long_run.regime(len(price)) if fit.long_run.cuts else None
    y, x, rows = ecm.design(price, cost, fit.u, fit.q, fit.r, d, tau=fit.tau)
    restriction = fit.restriction(hypothesis)
    if fit.differences:
        x, restriction = x[:, :-2], restriction[:, :-2]
    basis = null_space(restriction)
    beta, _, rank, _ = np.linalg.lstsq(x @ basis, y, rcond=None)
    if rank < basis.shape[1]:
        raise ValueError("Singular restricted regression")
    params = basis @ beta
    resid = y - x @ params
    if fit.differences:
        params = np.pad(params, (0, 2))
    return replace(fit, params=params, resid=resid, rows=rows)


def _wald_score(fit, hypothesis, n):
    if hypothesis == "H3" and not ecm.overlap(fit, n["min_regime_share"])["available"]:
        raise ValueError("Insufficient sign overlap")
    stat = ecm.wald(fit.params, fit.cov, fit.restriction(hypothesis))
    # Lag selection can change H1's dimension. Rank by its chi-square tail
    # within dimension, then calibrate that ranking against the null refits.
    value = -chi2.logsf(stat["statistic"], stat["df"])
    if np.isnan(value) or stat["statistic"] < 0:
        raise ValueError("Invalid Wald statistic")
    return value


def _pivots(fit, n):
    if not fit.differences and not ecm.overlap(fit, n["min_regime_share"])["available"]:
        raise ValueError("Insufficient sign overlap")
    result = ecm.area_delta(fit, n["horizon_weeks"], n["shock_pence"])
    if not np.isfinite(result["area"]):
        raise ValueError("Non-finite response")
    return result["area"], result["se"]


def _bounds(values, alpha):
    return np.quantile(values, [alpha / 2, 1 - alpha / 2], method="weibull")


def _tail(values, reference):
    return (1 + np.count_nonzero(values <= reference)) / (len(values) + 1)


def intervals(point, se, values, ses, margin, method):
    """Two-sided zero tests and two one-sided equivalence tests at 5% per fuel."""
    values, ses = np.asarray(values), np.asarray(ses)
    if not len(values) or len(values) != len(ses) or margin <= 0:
        raise ValueError("Invalid bootstrap sample or equivalence margin")
    samples = {"percentile": values, "basic": 2 * point - values}
    if se > 0 and np.isfinite(se) and np.all((ses > 0) & np.isfinite(ses)):
        samples["studentised"] = point - (values - point) * se / ses
    if method != "compare":
        if method not in samples:
            raise ValueError("Requested interval unavailable")
        samples = {method: samples[method]}
    result = {}
    for name, sample in samples.items():
        if not np.isfinite(sample).all():
            raise ValueError("Invalid bootstrap distribution")
        lower, upper = _bounds(sample, .05)
        low90, high90 = _bounds(sample, .10)
        p_zero = min(1., 2 * min(_tail(sample, 0), _tail(-sample, 0)))
        p_equiv = max(_tail(sample, -margin), _tail(-sample, -margin))
        result[name] = dict(ci95=(lower, upper), ci90=(low90, high90),
                            p_zero=p_zero, p_equiv=p_equiv,
                            rejects_zero=bool(lower > 0 or upper < 0),
                            equivalent=bool(low90 > -margin and high90 < margin))
    return result


def holm_slots(pvalues):
    """Keep unavailable slots for adjustment without reporting invented evidence."""
    if not pvalues or any(p is not None and not 0 <= p <= 1 for p in pvalues):
        raise ValueError("Expected probabilities or unavailable slots")
    adjusted = multipletests([1 if p is None else p for p in pvalues], method="holm")[1]
    return [None if p is None else float(a) for p, a in zip(pvalues, adjusted)]


def bootstrap(price, cost, *, cfg=None, hypothesis="area", draws=None, seed=None):
    """Unrestricted area or own-null Wald. No fitted lag orders or cuts enter refits."""
    cfg = config.load() if cfg is None else cfg
    n = cfg["national"]
    draws = n["bootstrap_draws"] if draws is None else draws
    if draws < 1:
        raise ValueError("No draws")
    root = np.random.SeedSequence(n["seed"] if seed is None else seed)
    original, blocks, refits = root.spawn(3)
    rng = np.random.default_rng(blocks)
    fit = ecm.fit_ecm(price, cost, cfg=cfg, seed=original)
    p, c = np.asarray(price), np.asarray(cost)
    if hypothesis == "area":
        point, se = _pivots(fit, n)
        generator = fit
    else:
        point = _wald_score(fit, hypothesis, n)
        generator = restrict(fit, p, c, hypothesis)
    lr, rows = generator.long_run, generator.rows
    length = int(np.ceil(len(rows) ** (1 / 3)))
    regimes = np.searchsorted(lr.cuts, rows, side="right")
    pools = []
    for regime in range(len(lr.cuts) + 1):
        mask = regimes == regime
        residuals = generator.resid[mask]
        if len(residuals) < length:
            raise ValueError("Insufficient observations in regime")
        pools.append((rows[mask], residuals - residuals.mean()))

    values, ses, selection, failures = [], [], [], {}
    for refit_seed in refits.spawn(draws):
        eps = np.zeros(len(p))
        for idx, pool in pools:
            eps[idx] = ecm._blocks(pool, len(idx), length, rng)
        try:
            with np.errstate(over="raise", invalid="raise", divide="raise"):
                star = ecm.recurse(generator.params, fit.q, fit.r, lr, c, eps, p,
                                   start=int(rows[0]), tau=fit.tau)
                if not np.isfinite(star).all() or np.max(np.abs(star)) > 1e6:
                    raise ValueError("Divergent simulated path")
                new = ecm.fit_ecm(star, c, cfg=cfg, seed=refit_seed)
                if hypothesis == "area":
                    v, err = _pivots(new, n)
                    if n["interval"] == "studentised" and not (np.isfinite(err) and err > 0):
                        raise ValueError("Invalid studentisation scale")
                    ses.append(err)
                else:
                    v = _wald_score(new, hypothesis, n)
                values.append(v)
                selection.append((new.q, new.r, new.long_run.cuts, new.complete, new.tau))
        except (ValueError, np.linalg.LinAlgError, FloatingPointError) as exc:
            reason = str(exc)
            failures[reason] = failures.get(reason, 0) + 1
    values = np.asarray(values)
    failed = draws - len(values)
    # Weibull two-sided 95% tails need at least 39 surviving observations.
    withheld = failed / draws > n["bootstrap_max_failure_share"] or len(values) < 39
    result = dict(point=point, fit=fit, draws=draws, failures=failed, reasons=failures,
                  values=values, selection=selection, withheld=withheld, block_length=length)
    if withheld:
        return result
    if hypothesis == "area":
        result["bias"] = float(values.mean() - point)
        result["intervals"] = intervals(point, se, values, ses, n["equivalence_margin"], n["interval"])
    else:
        result["p_boot"] = _tail(-values, -point)
    return result
