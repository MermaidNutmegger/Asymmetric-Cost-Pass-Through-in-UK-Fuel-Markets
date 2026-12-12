"""Private measurement audit. Count observable cuts lost to age filters."""
import csv
import hashlib
import io
from datetime import timedelta
from zoneinfo import ZoneInfo

import pandas as pd

from rf.archive_audit import HEADER, ID, event_time, revisions
from rf.provenance import REPO_ROOT

LIMITS = (7, 14, 30)
GRADES = ("E10", "B7S")


def daily_prices(data, observed):
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    if next(reader) != HEADER:
        raise ValueError("Unexpected archive schema")
    idx = HEADER.index
    # Early files have blank permanent flags. Only affirmative flags establish closure.
    flags = [idx("forecourts." + name + "_closure") for name in ("temporary", "permanent")]
    fields = {g: (idx("forecourts.fuel_price." + g),
                  idx("forecourts.price_change_effective_timestamp." + g)) for g in GRADES}
    seen = {}
    out = {g: {} for g in GRADES}
    for row in reader:
        key = row[idx(ID)]
        if len(row) != len(HEADER) or not key or seen.setdefault(key, row) != row:
            raise ValueError("Invalid or conflicting station records")
        if any(row[i] not in ("true", "false", "") for i in flags):
            raise ValueError("Unknown closure status")
        if any(row[i] == "true" for i in flags):
            continue
        for g, (price, stamp) in fields.items():
            if not row[price]:
                continue
            value = float(row[price])
            changed = event_time(row[stamp])
            if not changed or observed < changed or not 0 < value < float("inf"):
                raise ValueError("Invalid price or timestamp")
            out[g][key] = value, (observed - changed) / timedelta(days=1)
    return out


def placebo_gap(previous, current):
    """Fixed random groups measure averaging noise only. No actual rivalry data."""
    groups = [[], []]
    for key in sorted(previous.keys() & current.keys()):
        group = hashlib.sha256(("20261212:" + key).encode()).digest()[0] % 2
        groups[group].append(current[key][0] - previous[key][0])
    if not all(groups):
        raise ValueError("Empty placebo group")
    return sum(groups[1]) / len(groups[1]) - sum(groups[0]) / len(groups[0])


def compare(previous, current):
    pairs = [(previous[i], current[i]) for i in previous.keys() & current.keys()]
    cuts = [max(a[1], b[1]) for a, b in pairs if b[0] < a[0]]
    return dict(pairs=len(pairs), cuts=len(cuts),
                **{f"lost_{d}": sum(age > d for age in cuts) for d in LIMITS})


def run():
    folder = REPO_ROOT / "data/processed"
    audit = pd.read_csv(folder / "archive_audit.csv")
    daily = audit[audit.current_header].sort_values("commit_utc", kind="stable").drop_duplicates(
        "uk_day", keep="last")
    hashes = daily.set_index("revision").sha256.to_dict()
    previous_day = None
    rows = []
    for revision, stamp, data in revisions():
        if revision not in hashes:
            continue
        if hashlib.sha256(data).hexdigest() != hashes.pop(revision):
            raise ValueError("Archive audit mismatch")
        day = stamp.astimezone(ZoneInfo("Europe/London")).date()
        current = daily_prices(data, stamp)
        if previous_day is not None and day == previous_day + timedelta(days=1):
            for grade in GRADES:
                rows.append(dict(day=day, grade=grade,
                                 placebo=placebo_gap(previous[grade], current[grade]),
                                 **compare(previous[grade], current[grade])))
        previous_day, previous = day, current
    if hashes or not rows:
        raise ValueError("Incomplete archive audit")
    report = pd.DataFrame(rows)
    report.to_csv(folder / "quote_audit.csv", index=False)
    print(report.drop(columns=["day", "placebo"]).groupby("grade").sum())
    print(report.groupby("grade").placebo.std())


if __name__ == "__main__":
    run()
