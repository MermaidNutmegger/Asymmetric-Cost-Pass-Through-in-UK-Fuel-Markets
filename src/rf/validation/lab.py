"""Opt-in synthetic experiments. No market inputs, private seeds or dispatch."""
from dataclasses import dataclass
import warnings

import numpy as np
import pandas as pd
from statsmodels.tools.sm_exceptions import InterpolationWarning
from statsmodels.tsa.stattools import zivot_andrews

from rf import breaks, groundwork
from . import ecm, inference, review, scenarios


@dataclass(frozen=True)
class Market:
    price: np.ndarray
    latent: np.ndarray
    refined: np.ndarray
    brent: np.ndarray
    case: str
    area: float | None
    exact: frozenset
    structure: scenarios.Structure


def _ar(z, persistence):
    out = z.copy()
    for i in range(1, len(z)):
        out[i] = persistence * out[i-1] + np.sqrt(1-persistence**2) * z[i]
    return out


def economy(seed, *, weeks=240, cases=("symmetric", "symmetric"), rho=.5,
            structure=scenarios.Structure("stable"), proxy="both_noisy",
            noise="iid", scale=.30, theta=-.15):
    """One crude trend, two wholesale costs, two retail paths and one Brent series.

    Controls keep the same primitive shocks as the stressed versions. All magnitudes
    are design choices in pence per litre, not estimates of UK measurement error.
    """
    if weeks < 80 or len(cases) != 2 or not -1 <= rho <= 1:
        raise ValueError("Invalid synthetic market")
    if proxy not in ("exact", "refined_exact", "both_noisy", "delayed", "one_sided", "slow_rise"):
        raise ValueError("Unknown proxy design")
    if noise not in ("iid", "serial", "volatile", "combined"):
        raise ValueError("Unknown noise design")
    z = np.random.default_rng(seed).standard_normal((7, weeks))
    brent = 50 + np.cumsum(z[0])
    retail = (z[1], rho*z[1] + np.sqrt(1-rho**2)*z[2])
    stress = np.ones(weeks)
    stress[weeks//3:2*weeks//3] = 3.
    stress /= np.sqrt(np.mean(stress**2))
    markets = {}
    for j, fuel in enumerate(("petrol", "diesel")):
        wedge = 1.5 * _ar(z[3+j], .85)
        latent = brent + 5 + j
        if proxy != "exact":
            latent = latent + wedge
        refined = latent.copy()
        if proxy == "both_noisy":
            refined += .75 * _ar(z[5+j], .6)
        if proxy == "delayed":
            refined[1:] = latent[:-1]
        if proxy in ("one_sided", "slow_rise"):
            # One-week quote discrepancy. Next week's change includes catch-up.
            side = np.minimum if proxy == "one_sided" else np.maximum
            refined -= .6 * side(np.diff(latent, prepend=latent[0]), 0.)
        exact = {"latent"}
        if proxy in ("exact", "refined_exact"):
            exact.add("refined")
        if proxy == "exact":
            exact.add("brent")
        eps = retail[j]
        if noise in ("serial", "combined"):
            eps = _ar(eps, .45)
        if noise in ("volatile", "combined"):
            eps = eps * stress
        if cases[j] == "unrelated":
            price, area = 60 + np.cumsum(eps), None
        else:
            price, area = scenarios.generate(latent, .59*eps, structure, cases[j],
                                             scale=scale, theta=theta)
        markets[fuel] = Market(price, latent, refined, brent, cases[j], area,
                               frozenset(exact), structure)
    return markets


def true_null(market, benchmark, test):
    """None means unidentified for this benchmark, never a known alternative."""
    if benchmark not in market.exact or market.area is None:
        return None
    if test == "area":
        return abs(market.area) < 1e-9
    if test == "equivalence":
        return abs(market.area) >= 4 - 1e-9
    return {"H1": market.case in ("symmetric", "correction"),
            "H2": market.case in ("symmetric", "correction", "equal_sum"),
            "H3": market.case in ("symmetric", "short", "equal_sum")}[test]


def integration(series):
    """D16 candidate and older strict sensitivity on identical synthetic inputs."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", InterpolationWarning)
        rows = groundwork.roots(series)
    levels = []
    for row in rows[:2]:
        stat, _, critical, lag, cut = zivot_andrews(
            series.to_numpy().copy(), trim=.15, maxlag=groundwork.MAX_LAG,
            regression=row["deterministic"], autolag="BIC")
        row.update(za=stat, za_cut=cut, za_lag=lag, za_critical=critical["5%"])
        levels.append((row["adf"] < row["adf_5pct"], stat < critical["5%"],
                       row["kpss"] <= row["kpss_5pct"]))
    diff = rows[2]
    ok = diff["adf"] < diff["adf_5pct"] and diff["kpss"] <= diff["kpss_5pct"]
    return dict(maintained=bool(ok and not all(map(all, levels))),
                strict=bool(ok and not any(map(any, levels))), tests=rows)


def eligibility(price, cost):
    dates = pd.date_range("2000-01-03", periods=len(price), freq="W-MON")
    p, c = pd.Series(price, dates, name="p"), pd.Series(cost, dates, name="c")
    checks = [integration(s) for s in (p, c)]
    # Compute even when the level screen fails, for a common comparison denominator.
    profile = breaks.search(p, c, "C")
    best = profile.loc[profile.statistic.idxmin()]
    passed = bool(best.statistic < breaks.CRITICAL["C"])
    return dict(checks=checks, gh_cut=int(dates.get_loc(best.first_post)),
                gh_stat=float(best.statistic), gh_reject=passed,
                **{key: passed and all(row[key] for row in checks)
                   for key in ("maintained", "strict")})


def assess(market, benchmark, cfg, *, seed, draws, hypotheses=("area",),
           fixed_h1=False, feasible_split=False):
    """Apply eligibility once per outer sample. Preserve failed and ineligible slots."""
    if benchmark not in ("latent", "refined", "brent"):
        raise ValueError("Unknown benchmark")
    if cfg["national"]["first_stage"] == "differences":
        raise ValueError("Differences have a separate eligibility design")
    n = cfg["national"]
    if (n["horizon_weeks"], n["shock_pence"], n["equivalence_margin"]) != (8, 10., 4.):
        raise ValueError("Synthetic truth labels require the paired eight-week design")
    if not hypotheses or set(hypotheses) - {"area", "H1", "H2", "H3"}:
        raise ValueError("Unknown hypothesis")
    cost = getattr(market, benchmark)
    out = dict(truth={h: true_null(market, benchmark, h) for h in hypotheses},
               results={}, errors={})
    try:
        gate = eligibility(market.price, cost)
    except (ValueError, FloatingPointError, np.linalg.LinAlgError) as exc:
        out["errors"]["gate"] = str(exc)
        return out
    out["gate"] = gate
    if not gate["maintained"]:
        return out
    for h in hypotheses:
        try:
            record = inference.bootstrap(market.price, cost, cfg=cfg, hypothesis=h,
                                         seed=seed, draws=draws, fixed_cost_order=fixed_h1 and h == "H1",
                                         feasible_split=feasible_split)
            fit = record.pop("fit")
            record.update(cuts=fit.long_run.cuts, overlap=ecm.overlap(
                fit, cfg["national"]["min_regime_share"]), bg=fit.bg_path,
                q=fit.q, r=fit.r, slope=fit.long_run.slope_post, tau=fit.tau)
            out["results"][h] = record
        except (ValueError, FloatingPointError, np.linalg.LinAlgError) as exc:
            out["errors"][h] = str(exc)
    return out


def joint(markets, cfg, *, seed, draws, method, fixed_h1=False, feasible_split=False):
    """One experimental joint observation. No qualification or promotion decision."""
    if method not in ("basic", "percentile", "studentised"):
        raise ValueError("Specify one interval for scoring")
    if cfg["national"]["interval"] not in ("compare", method):
        raise ValueError("Mismatched interval settings")
    if set(markets) != set(review.FUELS) or not np.array_equal(
            markets["petrol"].brent, markets["diesel"].brent):
        raise ValueError("Require both fuels and one Brent history")
    outputs, probabilities, truths = {}, {}, {}
    numerical_loss = False
    for fuel, market in markets.items():
        for cost in ("refined", "brent"):
            hypotheses = ("area", "H1", "H2", "H3")
            result = assess(market, cost, cfg, seed=seed, draws=draws, hypotheses=hypotheses,
                            fixed_h1=fixed_h1, feasible_split=feasible_split)
            outputs[fuel, cost] = result
            numerical_loss |= bool(result["errors"])
            for h in (*hypotheses, "equivalence"):
                key = fuel, cost, h
                truths[key] = true_null(market, cost, h)
                probabilities[key] = None
                record = result["results"].get("area" if h == "equivalence" else h)
                if record is None:
                    continue
                if record["withheld"]:
                    numerical_loss = True
                    continue
                if h in ("area", "equivalence"):
                    d = review.decision(record, method, cfg)
                    if d is None:
                        numerical_loss = True
                        continue
                    probabilities[key] = (d["p_zero"] if h == "area" else
                                          d["p_equiv"] if d["interval_inside_margin"] else 1.)
                else:
                    probabilities[key] = record["p_boot"]

    def score(keys):
        return review.family({k: probabilities[k] for k in keys}, {k: truths[k] for k in keys}, keys)

    return dict(outputs=outputs, numerical_loss=numerical_loss,
                primary=score([(f, "refined", "area") for f in review.FUELS]),
                equivalence=score([(f, "refined", "equivalence") for f in review.FUELS]),
                secondary=score(review.SECONDARY))
