"""An individual synthetic validation repetition. No grid, scheduler or real price argument."""
from dataclasses import dataclass

import hashlib
import json

import numpy as np

from . import audit, ecm, inference, scenarios


def settings_hash(cfg):
    """Preserve the historical JSON spacing used in per-sample checksums."""
    return hashlib.sha256(json.dumps(cfg, sort_keys=True, allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True)
class Cell:
    number: int
    fuel: str
    benchmark: str
    case: str
    structure: scenarios.Structure
    noise_sd: float
    scale: float
    theta: float
    rho: float
    strength: float = .30


def repetition(cost, cell, cfg, *, root, stage, sample, hypothesis, draws):
    """The seed key refers to the input scenario, never the estimator or interval."""
    n = cfg["national"]
    fuel_index = {"petrol": 0, "diesel": 1}[cell.fuel]
    permitted = ("brent", ("gasoline", "ulsd")[fuel_index])
    if cell.benchmark not in permitted or cell.noise_sd <= 0:
        raise ValueError("Invalid benchmark or calibration")
    if n["first_stage"] == "differences" and cell.fuel != "petrol":
        raise ValueError("Differences fallback reserved for petrol")
    if stage == "final":
        if draws != cfg["validation"]["final_draws"] or n["interval"] == "compare":
            raise ValueError("Final settings must be fixed")
    sample_seed, boot_seed = audit.streams(root, stage, cell.number, sample)
    innovations = scenarios.shocks(len(cost), cell.rho, sample_seed)[fuel_index]
    p, truth = scenarios.generate(cost, innovations * cell.noise_sd, cell.structure, cell.case,
                                  scale=cell.scale, theta=cell.theta, strength=cell.strength,
                                  horizon=n["horizon_weeks"], shock=n["shock_pence"])
    result = inference.bootstrap(p, cost, cfg=cfg, hypothesis=hypothesis, draws=draws, seed=boot_seed)
    fit = result.pop("fit")
    if hypothesis == "area":
        paths = ecm.response_paths(fit.coef(), fit.q, fit.r, fit.long_run.slope_post,
                                   n["horizon_weeks"], n["shock_pence"], fit.tau)
        result.update(paths=paths.to_dict(orient="list"), slope=fit.long_run.slope_post,
                      overlap=None if fit.differences else ecm.overlap(fit, n["min_regime_share"]))
    result.update(settings_sha256=settings_hash(cfg), sample=sample, cell=cell.number, fuel=cell.fuel,
                  benchmark=cell.benchmark,
                  area_truth=truth, cuts=fit.long_run.cuts, bg_path=fit.bg_path,
                  q=fit.q, r=fit.r, diagnostic_passed=fit.complete, threshold=fit.tau)
    return result


def family_error(pairs, nulls):
    """Count rejections of at least one true null across paired fuel samples."""
    if len(nulls) != 2 or not any(nulls):
        raise ValueError("Specify at least one true null")
    if not len(pairs) or any(len(pair) != 2 for pair in pairs):
        raise ValueError("Require matched pairs")
    flags = []
    for pair in pairs:
        adjusted = inference.holm_slots(pair)
        flags.append(any(is_null and p is not None and p <= .05
                         for is_null, p in zip(nulls, adjusted)))
    return float(np.mean(flags))
