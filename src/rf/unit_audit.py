"""Count possible pound entries without changing a price or importing a panel."""
import csv
import hashlib
import io

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.csv as pcsv

from rf.archive_audit import revisions
from rf.provenance import REPO_ROOT


def counts(values):
    values = np.asarray(values, dtype=float)
    reference = values[np.isfinite(values) & (values >= 10)]
    if not len(reference):
        raise ValueError("No reference prices")
    median = np.median(reference)
    small = values[(values > 0) & (values < 10)]
    plausible = (small * 100 >= .5 * median) & (small * 100 <= 1.5 * median)
    return dict(positive=int(np.sum(np.isfinite(values) & (values > 0))),
                sub10=len(small), potential_pounds=int(plausible.sum()))


def run():
    folder = REPO_ROOT / "data/processed"
    expected = pd.read_csv(folder / "archive_audit.csv").set_index("revision").sha256.to_dict()
    fields = ["forecourts.fuel_price." + grade for grade in ("E10", "B7S")]
    rows = []
    for revision, stamp, data in revisions():
        if hashlib.sha256(data).hexdigest() != expected.pop(revision):
            raise ValueError("Archive digest mismatch")
        header = next(csv.reader(io.StringIO(data.split(b"\n", 1)[0].decode("utf-8-sig"))))
        if not all(field in header for field in fields):
            raise ValueError("Missing grade")
        table = pcsv.read_csv(pa.BufferReader(data),
                              read_options=pcsv.ReadOptions(use_threads=False),
                              parse_options=pcsv.ParseOptions(newlines_in_values=True),
                              convert_options=pcsv.ConvertOptions(
                                  include_columns=fields, column_types={k: pa.float64() for k in fields}))
        for key in fields:
            rows.append(dict(revision=revision, captured=stamp, grade=key.split(".")[-1],
                             **counts(table[key].to_numpy())))
    if expected:
        raise ValueError("Incomplete revision history")
    out = pd.DataFrame(rows)
    out.to_csv(folder / "unit_audit.csv", index=False)
    print(out.groupby("grade")[["positive", "sub10", "potential_pounds"]].sum())


if __name__ == "__main__":
    run()
