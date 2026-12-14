"""Small deterministic engineering checks only. Run from the repository root."""
import os
import sys
from collections import Counter
from copy import deepcopy
from pathlib import Path

for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np

from rf.validation import config, ecm, inference, lab, scenarios


def gates(cfg):
    for case, proxy, noise in (("symmetric", "exact", "iid"),
                               ("unrelated", "exact", "iid"),
                               ("equal_sum", "both_noisy", "combined")):
        m = lab.economy(13, proxy=proxy, cases=(case, "symmetric"), noise=noise)["petrol"]
        for benchmark in ("refined", "brent"):
            r = lab.assess(m, benchmark, cfg, seed=158, draws=39,
                           hypotheses=("area", "H1", "H2", "H3"))
            g = r.get("gate", {})
            print(case, benchmark, g.get("maintained"), g.get("strict"), g.get("gh_cut"),
                  "available", sum(not d["withheld"] for d in r["results"].values()), r["errors"])


def adversarial(cfg):
    structure = scenarios.Structure("two", (130, 320), (6., -4.), .85)
    for proxy in ("refined_exact", "both_noisy", "delayed", "one_sided", "slow_rise"):
        m = lab.economy(31, weeks=480, structure=structure, proxy=proxy, noise="combined")["petrol"]
        for stage in ("onestep", "static", "unit"):
            fit = ecm.fit_ecm(m.price, m.refined, cfg=cfg, first_stage=stage)
            print(proxy, stage, "slope, area", round(float(fit.long_run.slope_post), 3),
                  round(float(ecm.fit_area(fit, 8, 10.)), 3), "overlap", ecm.overlap(fit)["available"],
                  "BG", fit.complete)
    cfg = deepcopy(cfg)
    cfg["national"]["break_rule"] = "select"
    for h, fixed in (("area", False), ("H1", False), ("H1", True)):
        r = inference.bootstrap(m.price, m.latent, cfg=cfg, draws=39, seed=77, hypothesis=h,
                                fixed_cost_order=fixed)
        print(h, fixed, "cuts", r["fit"].long_run.cuts, "refit break counts",
              Counter(len(s[2]) for s in r["selection"]), "q",
              Counter(s[0] for s in r["selection"]), "failures", r["failures"])


def thresholds(cfg):
    # Same invented four paths as the preflight timing check.
    cfg = deepcopy(cfg)
    cfg["national"]["threshold"] = "estimate"
    from rf.validation import audit
    cost = 50 + np.random.default_rng(7021).normal(size=1068).cumsum()
    for i in range(4):
        gen, boot = audit.streams(7021, "screen", 100, i)
        price, _ = scenarios.generate(cost, .59 * scenarios.shocks(1068, 0., gen)[0],
                                      scenarios.Structure("step", (580,), (6.,)), "symmetric")
        for feasible in (False, True):
            try:
                r = inference.bootstrap(price, cost, cfg=cfg, seed=boot, draws=49,
                                        feasible_split=feasible)
                print("split", i, feasible, "failures", r["failures"], "withheld", r["withheld"])
            except ValueError as exc:
                print("split", i, feasible, str(exc))


if __name__ == "__main__":
    settings = config.load()
    gates(settings)
    adversarial(settings)
    thresholds(settings)
