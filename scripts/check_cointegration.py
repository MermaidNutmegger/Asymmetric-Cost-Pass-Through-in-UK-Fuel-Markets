"""Optional independent diagnostics on private panels exported by rf.breaks."""
from pathlib import Path

import pandas as pd
from arch.unitroot.cointegration import phillips_ouliaris

folder = Path(__file__).resolve().parents[1] / "data/processed/groundwork"
for timing in ("printed", "all_holidays", "prior_close"):
    panel = pd.read_csv(folder / f"{timing}_check.csv", index_col=0)
    result = phillips_ouliaris(panel.petrol_pretax, panel[["brent"]], trend="c",
                              test_type="Zt", kernel="bartlett")
    print(timing, result.stat, result.pvalue, result.bandwidth)
