"""Timing only. No bootstrap, market files or statistical decisions."""
import os
import sys
from pathlib import Path
from statistics import median
from timeit import repeat

for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np

from rf.validation import ecm, lab, scenarios


def benchmark(label, original, optimised, args):
    """Median single-call time in milliseconds, after verifying equality."""
    np.testing.assert_equal(original(*args), optimised(*args))
    def measure(fn):
        return median(repeat(lambda: fn(*args), number=8, repeat=5))*125
    before, after = measure(original), measure(optimised)
    print(f"{label}: {before:.3f} -> {after:.3f} ms ({before/after:.2f}x)")


if __name__ == "__main__":
    market = lab.economy(91, weeks=1068, structure=scenarios.Structure("step", (580,), (6.,)))["petrol"]
    for q, r in ((2, 1), (8, 8)):
        f = ecm.fit_ecm(market.price, market.latent, q=q, r=r, cut=580, bg=False)
        errors = np.zeros_like(market.price)
        errors[f.rows] = f.resid
        benchmark(f"area q={q},r={r}", ecm.area_delta_reference, ecm.area_delta, (f, 8, 10.))
        benchmark(f"price recursion q={q},r={r}", ecm.recurse_reference, ecm.recurse,
                  (f.params, q, r, f.long_run, market.latent, errors, market.price, int(f.rows[0])))
        y, x, rows = ecm.design(market.price, market.latent, f.u, q, r, f.long_run.regime(1068))
        benchmark(f"threshold q={q},r={r}", ecm.threshold_reference, ecm.estimate_threshold,
                  (y, x, f.u[rows-1]))
