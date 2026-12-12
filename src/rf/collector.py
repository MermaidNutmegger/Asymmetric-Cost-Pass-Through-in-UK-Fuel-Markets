"""Archive the public Fuel Finder CSV and index private, validated station snapshots."""
import csv
import hashlib
import re
import io
import logging
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import pandas as pd

from rf.provenance import REPO_ROOT, record_source, sha256

PORTAL = "https://www.developer.fuel-finder.service.gov.uk/fuel-finder/access-latest-fuelprices"
# Actual public header, 12 December 2026. See docs/SOURCES.md for guide differences.
HEADER = Path(__file__).with_name("fuel_header.txt").read_text(encoding="utf8").splitlines()
ID = "forecourts.node_id"
# Operational thresholds and alternatives are in docs/DECISIONS.md, D3.
MIN_RETAINED = 0.90
MAX_AGE = timedelta(hours=36)


def parse_snapshot(content: bytes) -> pd.DataFrame:
    """Reject partial records and schema drift before indexing. Leave prices as reported."""
    reader = csv.reader(io.StringIO(content.decode("utf-8-sig"), newline=""), strict=True)
    if next(reader, None) != HEADER:
        raise ValueError("Fuel Finder header changed")
    rows = []
    for row in reader:
        if len(row) != len(HEADER):
            raise ValueError(f"Wrong field count at line {reader.line_num}")
        rows.append(row)
    frame = pd.DataFrame(rows, columns=HEADER, dtype="str")
    if frame.empty or frame[ID].str.strip().eq("").any() or frame[ID].duplicated().any():
        raise ValueError("Empty snapshot, missing station ID or duplicate station ID")
    # Contact data are irrelevant to price research. Keep them out of derived files.
    frame = frame.drop(columns=["forecourts.public_phone_number"])
    for name in frame.columns:
        if "timestamp" in name:
            # Explicit offset avoids interpreting a British summer observation as local PC time.
            values = frame[name].str.split(" (", regex=False).str[0].replace("", pd.NA)
            frame[name] = pd.to_datetime(values, format="%a %b %d %Y %H:%M:%S GMT%z", utc=True)
    return frame


def archive(content, retrieved, published, root=REPO_ROOT):
    """Write exclusively, then log even a malformed download so failures are auditable."""
    if retrieved.utcoffset() is None or published.utcoffset() is None:
        raise ValueError("Timezone required")
    retrieved = retrieved.astimezone(timezone.utc)
    published = published.astimezone(timezone.utc)
    raw = root / "data/raw" / retrieved.strftime("fuel_finder_%Y%m%dT%H%M%SZ.csv")
    raw.parent.mkdir(parents=True, exist_ok=True)
    with raw.open("xb") as f:
        f.write(content)
    record_source(raw, PORTAL, "OGL v3.0 (subject to exclusions)",
                  notes=f"Private CSV. Portal update {published.isoformat()}",
                  retrieved=retrieved, sources_md=root / "docs/SOURCES.md")
    return raw


def index_snapshot(raw, published, root=REPO_ROOT):
    """Index one retrieval once. Compare with accepted observations, never rejected rows."""
    retrieved = datetime.strptime(raw.name, "fuel_finder_%Y%m%dT%H%M%SZ.csv").replace(tzinfo=timezone.utc)
    if published.utcoffset() is None:
        raise ValueError("Timezone required")
    published = published.astimezone(timezone.utc)
    if not timedelta(0) <= retrieved - published <= MAX_AGE:
        raise ValueError("Stale or future portal update")
    digest = sha256(raw)
    log = (root / "docs/SOURCES.md").read_text(encoding="utf8").splitlines()
    if not any(raw.name in row and f"| {digest} |" in row for row in log):
        raise ValueError("Unlogged or altered CSV")
    frame = parse_snapshot(raw.read_bytes())
    frame["retrieved_utc"] = retrieved
    frame["published_utc"] = published
    frame["source_sha256"] = digest
    folder = root / "data/processed"
    folder.mkdir(exist_ok=True)
    target = folder / raw.with_suffix(".parquet").name
    with duckdb.connect(str(folder / "stations.duckdb")) as db:
        db.execute("SET TimeZone = 'UTC'")
        db.register("incoming", frame)
        db.execute("CREATE TABLE IF NOT EXISTS snapshots AS SELECT * FROM incoming LIMIT 0")
        existing = db.execute(
            "SELECT count(*), min(source_sha256), min(published_utc) FROM snapshots WHERE retrieved_utc = ?",
            [retrieved],
        ).fetchone()
        if existing[0]:
            if existing != (len(frame), digest, published):
                raise ValueError("Conflicting snapshot at this retrieval time")
            if target.exists():
                return len(frame)
        previous = db.execute(
            """SELECT count(*), published_utc FROM snapshots WHERE retrieved_utc < ?
               GROUP BY retrieved_utc, published_utc ORDER BY retrieved_utc DESC LIMIT 1""",
            [retrieved],
        ).fetchone()
        logging.info("UTC %s, stations %d, previous %s", retrieved, len(frame), previous)
        if previous and len(frame) < previous[0] * MIN_RETAINED:
            raise ValueError(f"Station count dropped from {previous[0]} to {len(frame)}")
        if previous and published < previous[1]:
            raise ValueError("Portal update moved backwards")
        temp = target.with_suffix(".parquet.part")
        frame.to_parquet(temp, compression="zstd", index=False)
        temp.replace(target)
        if not existing[0]:
            db.execute("INSERT INTO snapshots BY NAME SELECT * FROM incoming")
    return len(frame)


class PortalUnavailable(RuntimeError):
    """The public download failed before a CSV could be validated."""


def publication_utc(label):
    """Treat the portal display as a UK wall clock. Reject ambiguous DST boundaries."""
    zone = ZoneInfo("Europe/London")
    local = datetime.strptime(label, "%d %B %Y at %I:%M %p")
    first = local.replace(tzinfo=zone, fold=0)
    if first.utcoffset() != local.replace(tzinfo=zone, fold=1).utcoffset():
        raise ValueError("Ambiguous or nonexistent portal time")
    return first.astimezone(timezone.utc)


def public_csv():
    """Forward only known error codes. Never log signed download links."""
    try:
        response = subprocess.run(
            ["node", str(REPO_ROOT / "scripts/fuel_browser.cjs"), PORTAL],
            capture_output=True, timeout=120, check=False,
        )
    except subprocess.TimeoutExpired:
        raise PortalUnavailable("Fuel Finder browser timed out") from None
    if response.returncode:
        reason = response.stderr.decode(errors="replace").strip()
        if not re.fullmatch(r"HTTP [45][0-9]{2}|navigation|publication|download|browser", reason):
            reason = "browser runner failed"
        raise PortalUnavailable(f"Fuel Finder portal unavailable ({reason})")
    label, content = response.stdout.split(b"\n", 1)
    retrieved = datetime.now(timezone.utc)
    published = publication_utc(label.decode())
    return content, retrieved, published


def check_release(content, published, root=REPO_ROOT):
    """Prevent logging the same official release again on a scheduled retry."""
    path = root / "data/processed/stations.duckdb"
    if not path.exists():
        return
    with duckdb.connect(str(path), read_only=True) as db:
        last = db.execute(
            "SELECT published_utc, source_sha256 FROM snapshots ORDER BY retrieved_utc DESC LIMIT 1"
        ).fetchone()
    if last and (published <= last[0] or hashlib.sha256(content).hexdigest() == last[1]):
        raise PortalUnavailable("Fuel Finder portal returned an unchanged or older release")


def collect():
    """Keep the official portal first and fail closed on invalid data."""
    try:
        content, retrieved, published = public_csv()
        check_release(content, published)
    except PortalUnavailable as error:
        from rf.fallback import recover
        logging.warning("%s. Trying the independent archive.", error)
        return recover()
    raw = archive(content, retrieved, published)
    count = index_snapshot(raw, published)
    print(f"OFFICIAL: {count} stations, published {published.isoformat()}")
    return count


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    collect()
