"""Preserve an independent copy when the official CSV is unavailable.

Do not infer a publication time or append to the official station panel.
"""
import hashlib
import re
from datetime import datetime, timedelta, timezone

import duckdb
import pandas as pd
import pyarrow.parquet as pq
import requests

from rf.provenance import REPO_ROOT, record_source, sha256

# D8 in docs/DECISIONS.md. Only fetch data.csv at a pinned public revision.
REPOSITORY = "matthewgall/fuelfinder-archive"
API = f"https://api.github.com/repos/{REPOSITORY}"


def fetch(url):
    response = requests.get(url, timeout=45, allow_redirects=False)
    if response.status_code != 200:
        raise RuntimeError(f"Fuel Finder archive HTTP {response.status_code}")
    return response


def latest_file():
    """Check that the raw bytes match the Git object for the selected revision."""
    history = fetch(f"{API}/commits?path=data.csv&per_page=1").json()
    revision = history[0]["sha"]
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Invalid archive revision")
    committed = datetime.fromisoformat(history[0]["commit"]["committer"]["date"])
    info = fetch(f"{API}/contents/data.csv?ref={revision}").json()
    url = f"https://raw.githubusercontent.com/{REPOSITORY}/{revision}/data.csv"
    content = fetch(url).content
    # Git blob identity checks delivery integrity, not government authenticity.
    header = f"blob {len(content)}\0".encode()
    if len(content) != info["size"] or hashlib.sha1(header + content).hexdigest() != info["sha"]:
        raise ValueError("Archive content does not match Git revision")
    return content, revision, committed, url


def latest_submission(frame):
    """Use actual submission activity as a freshness check, never as publication time."""
    stamp = frame.filter(like="price_submission_timestamp").max().max()
    if pd.isna(stamp):
        raise ValueError("No price submission times")
    return stamp


def read_backup(path, root=REPO_ROOT):
    """Verify the private Parquet against its raw bytes and provenance."""
    frame = pd.read_parquet(path)
    raw = root / "data/raw/fallback" / path.with_suffix(".csv").name
    digest = sha256(raw)
    log = (root / "docs/SOURCES.md").read_text(encoding="utf8")
    if not any(raw.name in row and digest in row for row in log.splitlines()):
        raise ValueError("Unlogged or changed backup")
    if frame.empty or not frame.source_sha256.eq(digest).all():
        raise ValueError("Backup digest mismatch")
    from rf.collector import parse_snapshot
    original = parse_snapshot(raw.read_bytes())
    # Parquet promotes second-precision empty timestamp columns to milliseconds.
    for name in original.select_dtypes(include="datetimetz"):
        original[name] = original[name].dt.as_unit("ns")
        frame[name] = frame[name].dt.as_unit("ns")
    if not frame[original.columns].equals(original):
        raise ValueError("Backup data mismatch")
    return frame


def preserve(content, revision, committed, url, now, root=REPO_ROOT):
    """Quarantine a fresh release until compared with an official retrieval."""
    from rf.collector import MAX_AGE, MIN_RETAINED, parse_snapshot

    if not timedelta(0) <= now - committed <= MAX_AGE:
        raise ValueError("Stale or future archive commit")
    frame = parse_snapshot(content)
    latest = latest_submission(frame)
    if not timedelta(0) <= now - latest <= MAX_AGE:
        raise ValueError("Stale or future submission data")
    digest = hashlib.sha256(content).hexdigest()
    folder = root / "data/processed/fallback"
    target = folder / f"archive_{revision}.parquet"
    database = root / "data/processed/stations.duckdb"
    with duckdb.connect(str(database), read_only=True) as db:
        published, count, previous_hash = db.execute(
            """SELECT published_utc, count(*), min(source_sha256) FROM snapshots
               GROUP BY retrieved_utc, published_utc ORDER BY retrieved_utc DESC LIMIT 1"""
        ).fetchone()
    if latest <= published or digest == previous_hash:
        raise ValueError("Archive does not advance the official capture")
    if len(frame) < count * MIN_RETAINED:
        raise ValueError(f"Archive count dropped from {count} to {len(frame)}")
    if target.exists():
        saved = read_backup(target, root)
        if not saved.source_sha256.eq(digest).all() or saved.retrieved_utc.iloc[0].date() != now.date():
            raise ValueError("Archive changed or has not advanced since yesterday")
        return len(saved), "already preserved"
    prior = list(folder.glob("archive_*.parquet"))
    if prior:
        newest = max(prior, key=lambda p: pq.read_table(p, columns=["retrieved_utc"])[0][0].as_py())
        previous = read_backup(newest, root)
        if latest <= latest_submission(previous) or len(frame) < len(previous) * MIN_RETAINED:
            raise ValueError("Archive activity did not advance or station count dropped")
    raw = root / "data/raw/fallback" / target.with_suffix(".csv").name
    raw.parent.mkdir(parents=True, exist_ok=True)
    folder.mkdir(parents=True, exist_ok=True)
    with raw.open("xb") as f:
        f.write(content)
    record_source(raw, url, "Archive cites OGL v3.0, exclusions apply",
                  notes=f"Private fallback only. Git commit {committed.isoformat()}. Official publication unknown.",
                  retrieved=now, sources_md=root / "docs/SOURCES.md")
    frame["source_sha256"] = digest
    frame["archive_revision"] = revision
    frame["archive_commit_utc"] = committed.astimezone(timezone.utc)
    frame["retrieved_utc"] = now
    temp = target.with_suffix(".parquet.part")
    frame.to_parquet(temp, compression="zstd", index=False)
    temp.replace(target)
    read_backup(target, root)
    return len(frame), "preserved"


def recover():
    source = latest_file()
    count, action = preserve(*source, now=datetime.now(timezone.utc))
    print(f"BACKUP ONLY: {count} stations {action}. Official publication unverified.")
    return count


if __name__ == "__main__":
    recover()
