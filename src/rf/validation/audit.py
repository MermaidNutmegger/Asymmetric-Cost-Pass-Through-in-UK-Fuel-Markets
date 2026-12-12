"""Commitment, paired random streams and decision rules. No experiment launcher."""
import hashlib
import secrets
from pathlib import Path

import numpy as np
from statsmodels.stats.proportion import proportion_confint

from . import config


def commit_seed(private: Path, public: Path):
    """Create once. The commitment is SHA-256 of the exact 16 private bytes."""
    if public.exists() or private.exists():
        raise FileExistsError("Refusing to replace an existing seed or commitment")
    root = secrets.token_bytes(16)
    with private.open("xb") as stream:
        stream.write(root)
    with public.open("x", encoding="ascii", newline="\n") as stream:
        stream.write(hashlib.sha256(root).hexdigest() + "\n")


def verify_seed(private: Path, public: Path):
    root = private.read_bytes()
    if len(root) != 16 or hashlib.sha256(root).hexdigest() != public.read_text().strip():
        raise ValueError("Seed commitment mismatch")
    return int.from_bytes(root, "big")


def streams(root, stage, cell_id, sample_id):
    """Candidate identity is deliberately absent. Paired methods see identical draws."""
    stage_id = {"screen": 0, "final": 1}[stage]
    seq = np.random.SeedSequence(root, spawn_key=(stage_id, cell_id, sample_id))
    sample, bootstrap = seq.spawn(2)
    return sample, bootstrap.generate_state(4)


def size_gate(rejections, total, stage, cfg=None):
    """Conventional independent repetitions only. Pooled warp-speed draws are ineligible."""
    v = (cfg or config.load())["validation"]
    required = {"screen": v["screen_samples"], "final": v["final_samples"]}[stage]
    if total != required or not 0 <= rejections <= total:
        raise ValueError("Require the complete planned sample")
    interval = proportion_confint(rejections, total, alpha=.05, method="wilson")
    if stage == "screen":
        passed = rejections <= v["screen_max_rejections"]
    else:
        passed = rejections / total <= v["max_size"] and interval[1] <= v["max_wilson"]
    return dict(rate=rejections / total, wilson=interval, passed=bool(passed))


def evaluate(estimates, bounds, truth, cfg=None):
    """Single final cell. Unavailable fits cannot silently shrink the denominator."""
    cfg = cfg or config.load()
    v = cfg["validation"]
    points, limits = np.asarray(estimates, float), np.asarray(bounds, float)
    n = v["final_samples"]
    if points.shape != (n,) or limits.shape != (n, 2):
        raise ValueError("Incomplete cell")
    low, high = limits.T
    if (not np.isfinite(points).all() or not np.isfinite(limits).all() or
            not np.isfinite(truth) or (low > high).any()):
        raise ValueError("Invalid or withheld fit in cell")
    covered = (low <= truth) & (truth <= high)
    coverage = float(covered.mean())
    bias = float(points.mean() - truth)
    mcse = float(points.std(ddof=1) / np.sqrt(n))
    tolerance = max(v["bias_absolute"], v["bias_fraction"] * abs(truth))
    result = dict(bias=bias, bias_interval=(bias - 1.96 * mcse, bias + 1.96 * mcse),
                  mcse=mcse, coverage=coverage, tolerance=tolerance)
    if abs(truth) < 1e-9:
        size = size_gate(int((~covered).sum()), n, "final", cfg)
        result.update(size=size)
        ok = size["passed"]
    else:
        result.update(wrong_sign=float((points * truth < 0).mean()))
        ok = v["coverage"][0] <= coverage <= v["coverage"][1]
    result["passed"] = bool(ok and abs(bias) <= tolerance)
    return result
