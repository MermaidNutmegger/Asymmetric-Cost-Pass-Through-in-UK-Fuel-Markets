"""Load the proposed protocol parameters from one file, so code and plan cannot drift."""
import hashlib
import tomllib
from pathlib import Path

from rf.provenance import REPO_ROOT

PATH = REPO_ROOT / "config" / "validation.toml"


def load(path: str | Path = PATH) -> dict:
    """Parse and sanity-check the proposal parameters. Fail loudly on impossible values."""
    with open(path, "rb") as f:
        cfg = tomllib.load(f)
    n = cfg["national"]
    if not 1 <= n["horizon_weeks"] <= 52 or n["shock_pence"] <= 0:
        raise ValueError("Invalid horizon or shock size")
    if not (0 <= n["q_max"] <= 12 and 1 <= n["r_max"] <= 12 and n["hac_lags"] >= 0):
        raise ValueError("Invalid lag limits")
    if not 0 < n["trim"] < 0.5 or not 0 < n["min_regime_share"] < 0.5:
        raise ValueError("Invalid trimming or overlap share")
    if max(n["report_weeks"]) > n["horizon_weeks"] or min(n["report_weeks"]) < 1:
        raise ValueError("Reported weeks must lie inside the horizon")
    for key, allowed in {
        "first_stage": ("static", "onestep", "unit", "differences"),
        "threshold": ("zero", "estimate"),
        "interval": ("compare", "basic", "percentile", "studentised"),
        "model": ("C", "C/S"),
        "break_rule": ("stable", "one", "two", "select"),
    }.items():
        if n[key] not in allowed:
            raise ValueError(f"Unknown {key}")
    if n["first_stage"] == "unit" and n["model"] != "C":
        raise ValueError("A fixed unit slope cannot also shift")
    if n["first_stage"] == "differences" and n["threshold"] != "zero":
        raise ValueError("No equilibrium threshold in differences")
    if not (n["bootstrap_draws"] > 0 and n["calibration_draws"] > 0 and
            0 <= n["bootstrap_max_failure_share"] < 1 and n["equivalence_margin"] > 0
            and 0 < n["second_share"] < 1 and 0 < n["bg_alpha"] < 1
            and n["bg_lags"] and min(n["bg_lags"]) > 0):
        raise ValueError("Invalid resampling or diagnostic parameters")
    v = cfg["validation"]
    lo, hi = v["coverage"]
    if not (0 < lo < hi < 1 and 0 < v["max_size"] <= v["max_wilson"] < 1
            and 0 < v["power_target"] < 1 and 0 < v["screen_max_rejections"] < v["screen_samples"]
            and v["final_samples"] > 1 and v["final_draws"] >= 39
            and v["bias_absolute"] > 0 and v["bias_fraction"] > 0
            and all(-1 <= rho <= 1 for rho in v["correlations"])):
        raise ValueError("Invalid qualification criteria")
    return cfg


def digest(path: str | Path = PATH) -> str:
    """SHA-256 of the exact bytes, to record beside any result produced with them."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
