"""Audit an immutable, private archive copy without appending observations to DuckDB."""
import csv
import hashlib
import io
import unicodedata
from collections import Counter
import subprocess
from datetime import datetime, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

import pandas as pd

from rf.collector import HEADER, ID
from rf.fallback import REPOSITORY
from rf.provenance import REPO_ROOT, record_source, sha256

# Original audit cutoff. See docs/SOURCES.md. Do not fetch into the frozen mirror.
REVISION = "f4e09e4fb209e3520cdbd02cf8b7f818007b6157"
MIRROR = REPO_ROOT / "data/raw/history.git"
URL = f"https://github.com/{REPOSITORY}.git"


def acquire():
    """Fetch once. The Git pack is the raw download. CSV blobs stay in memory."""
    subprocess.run(["git", "clone", "--bare", "--single-branch", "--no-tags", URL, str(MIRROR)],
                   check=True)
    for pack in MIRROR.glob("objects/pack/*.pack"):
        record_source(pack, URL, "Archive CSV cites OGL v3.0, exclusions apply",
                      f"Private history audit through {REVISION}. No redistribution.")


def revisions():
    """Refuse an unlogged or changed pack before reading historical revisions."""
    log = (REPO_ROOT / "docs/SOURCES.md").read_text(encoding="utf8").splitlines()
    packs = list(MIRROR.glob("objects/pack/*.pack"))
    if not packs:
        raise ValueError("Missing private audit pack")
    for pack in packs:
        digest = sha256(pack)
        if not any(pack.name in row and digest in row for row in log):
            raise ValueError("Unlogged or changed archive pack")
    command = ["git", "-C", str(MIRROR)]
    history = subprocess.check_output(command + [
        "log", "--reverse", "--format=%H %ct", REVISION, "--", "data.csv"
    ], text=True)
    with subprocess.Popen(command + ["cat-file", "--batch"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as git:
        for line in history.splitlines():
            revision, seconds = line.split()
            git.stdin.write(f"{revision}:data.csv\n".encode())
            git.stdin.flush()
            blob, kind, size = git.stdout.readline().split()
            data = git.stdout.read(int(size))
            expected = hashlib.sha1(b"blob " + size + b"\0" + data).hexdigest().encode()
            if kind != b"blob" or blob != expected or git.stdout.read(1) != b"\n":
                raise ValueError(f"Bad Git blob at {revision}")
            yield revision, datetime.fromtimestamp(int(seconds), timezone.utc), data
        git.stdin.close()
        if git.wait():
            raise RuntimeError("Archive reader failed")


@lru_cache(maxsize=100000)
def event_time(value):
    """Parse only timestamp strings with an explicit UTC offset."""
    try:
        return datetime.strptime(value.split(" (")[0], "%a %b %d %Y %H:%M:%S GMT%z")
    except ValueError:
        return None


def brand_key(text):
    """Collapse case and whitespace variants. A brand key is not a legal operator."""
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def audit_csv(data, observed, brands=None):
    """Check station identity and timestamp support. Never infer events between snapshots."""
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    header = next(reader)
    if len(set(header)) != len(header):
        raise ValueError("Duplicate field name")
    id_col = header.index(ID)
    brand_col = header.index("forecourts.brand_name")
    fields = {}
    stats = dict(columns=len(header), current_header=header == HEADER,
                 header_hash=hashlib.sha256(repr(header).encode()).hexdigest(),
                 rows=0, malformed=0, missing_id=0, duplicate_id=0)
    for fuel in ("E10", "B7S"):
        price = header.index("forecourts.fuel_price." + fuel)
        stamp = "forecourts.price_change_effective_timestamp." + fuel
        fields[fuel] = price, header.index(stamp) if stamp in header else None
        stats[fuel + "_field"] = stamp in header
        for key in ("priced", "no_time", "bad_time", "future", "older_7", "older_14", "older_30"):
            stats[fuel + "_" + key] = 0
    ids = set()
    seen = {}
    stats["conflicting_duplicates"] = 0
    for row in reader:
        stats["rows"] += 1
        if len(row) != len(header):
            stats["malformed"] += 1
            continue
        if brands is not None:
            brands[row[brand_col]] += 1
        station = row[id_col].strip()
        if not station:
            stats["missing_id"] += 1
        elif station in ids:
            stats["duplicate_id"] += 1
            stats["conflicting_duplicates"] += int(row != seen[station])
        else:
            ids.add(station)
            seen[station] = row
        for fuel, (price, stamp) in fields.items():
            if not row[price].strip():
                continue
            stats[fuel + "_priced"] += 1
            if stamp is None or not row[stamp].strip():
                stats[fuel + "_no_time"] += 1
                continue
            when = event_time(row[stamp])
            if when is None:
                stats[fuel + "_bad_time"] += 1
            elif when > observed:
                stats[fuel + "_future"] += 1
            else:
                age_days = (observed - when).total_seconds() / 86400
                for threshold in (7, 14, 30):
                    if age_days > threshold:
                        stats[f"{fuel}_older_{threshold}"] += 1
    stats["stations"] = len(ids)
    return stats, ids


def run():
    """Save only per-revision diagnostics and hashes. Use UK days for coverage."""
    direct = {sha256(p) for p in (REPO_ROOT / "data/raw").glob("fuel_finder_*.csv")}
    previous = set()
    records = []
    brands = Counter()
    for revision, observed, data in revisions():
        stats, ids = audit_csv(data, observed, brands)
        digest = hashlib.sha256(data).hexdigest()
        records.append(dict(revision=revision, commit_utc=observed,
                            uk_day=observed.astimezone(ZoneInfo("Europe/London")).date(),
                            sha256=digest, matches_direct=digest in direct,
                            absent=len(previous - ids), added=len(ids - previous), **stats))
        previous = ids
    mapping = pd.DataFrame([{"raw": label, "key": brand_key(label), "row_count": count}
                            for label, count in brands.items()])
    mapping.to_parquet(REPO_ROOT / "data/processed/archive_brands.parquet", index=False)
    table = pd.DataFrame(records)
    table.to_csv(REPO_ROOT / "data/processed/archive_audit.csv", index=False)
    print(table.groupby("header_hash").agg({"stations": ["min", "max"],
                                           "uk_day": ["min", "max", "count"]}).to_string())


if __name__ == "__main__":
    run()
