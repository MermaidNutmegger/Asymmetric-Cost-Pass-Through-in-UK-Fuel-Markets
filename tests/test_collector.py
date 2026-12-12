import csv
import io
from datetime import datetime, timedelta, timezone

import duckdb
import pandas as pd
import pytest

from rf.collector import HEADER, ID, archive, index_snapshot, parse_snapshot

START = datetime(2026, 12, 12, 9, tzinfo=timezone.utc)


def example(count):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, HEADER)
    writer.writeheader()
    for i in range(count):
        writer.writerow({ID: f"station{i}", "forecourts.public_phone_number": "excluded",
                         "forecourt_update_timestamp": "Sun Jul 05 2026 13:00:00 GMT+0100 (BST)"})
    return buffer.getvalue().encode()


def save(root, n, hour=0):
    (root / "docs").mkdir(exist_ok=True)
    when = START + timedelta(hours=hour)
    return archive(example(n), when, when, root)


def test_csv_schema_and_utc():
    data = example(2)
    frame = parse_snapshot(data)
    assert "forecourts.public_phone_number" not in frame
    assert frame.forecourt_update_timestamp.iloc[0] == pd.Timestamp("2026-07-05T12:00Z")
    for bad in (b"html", example(0), data.replace(b"station1", b"station0"),
                data.replace(b"station1", b""), data + b"partial,row\n"):
        with pytest.raises(ValueError):
            parse_snapshot(bad)


def test_provenance_and_no_overwrite(tmp_path):
    raw = save(tmp_path, 2)
    assert raw.name == "fuel_finder_20261212T090000Z.csv"
    assert raw.name in (tmp_path / "docs/SOURCES.md").read_text()
    with pytest.raises(FileExistsError):
        save(tmp_path, 3)
    assert raw.read_bytes() == example(2)
    raw.write_bytes(example(1))  # simulate corruption in the disposable fixture
    with pytest.raises(ValueError, match="altered"):
        index_snapshot(raw, START, tmp_path)


def test_monitor_and_replay(tmp_path):
    raw = save(tmp_path, 10)
    assert index_snapshot(raw, START, tmp_path) == 10
    assert index_snapshot(raw, START, tmp_path) == 10
    with pytest.raises(ValueError, match="dropped"):
        index_snapshot(save(tmp_path, 8, 1), START, tmp_path)
    assert index_snapshot(save(tmp_path, 9, 2), START, tmp_path) == 9
    folder = tmp_path / "data/processed"
    assert len(list(folder.glob("*.parquet"))) == 2
    assert len(pd.read_parquet(folder / raw.with_suffix(".parquet").name)) == 10
    with duckdb.connect(str(folder / "stations.duckdb")) as db:
        assert db.execute("SELECT count(*) FROM snapshots").fetchone() == (19,)


@pytest.mark.parametrize("hours", [-1, 37])
def test_update_clock(tmp_path, hours):
    with pytest.raises(ValueError, match="Stale or future"):
        index_snapshot(save(tmp_path, 1), START - timedelta(hours=hours), tmp_path)


def test_public_download_redacts_unknown_browser_errors(monkeypatch):
    from subprocess import CompletedProcess
    from rf import collector

    for detail, expected in [(b"HTTP 403\n", "HTTP 403"), (b"https://example.org/private", "runner failed")]:
        result = CompletedProcess([], 1, b"", detail)
        monkeypatch.setattr(collector.subprocess, "run", lambda *a, **kw: result)
        with pytest.raises(collector.PortalUnavailable, match=expected) as exc:
            collector.public_csv()
        assert "private" not in str(exc.value)


def test_same_release_or_same_content_cannot_advance_clock(tmp_path):
    from rf.collector import PortalUnavailable, check_release

    index_snapshot(save(tmp_path, 2), START, tmp_path)
    with pytest.raises(PortalUnavailable):
        check_release(example(3), START, tmp_path)
    with pytest.raises(PortalUnavailable):
        check_release(example(2), START + timedelta(hours=6), tmp_path)
    check_release(example(3), START + timedelta(hours=6), tmp_path)


def test_fallback_is_private_fresh_and_idempotent(tmp_path):
    from rf.fallback import preserve, read_backup

    index_snapshot(save(tmp_path, 10), START, tmp_path)
    now = START + timedelta(hours=7)

    def store(n, revision="a", when=now):
        return preserve(dated_example(n), revision * 40, now, "https://example.org/data.csv", when, tmp_path)

    with pytest.raises(ValueError, match="count dropped"):
        store(8)
    assert store(11) == (11, "preserved")
    assert store(11) == (11, "already preserved")
    with pytest.raises(ValueError, match="yesterday"):
        store(11, when=now + timedelta(days=1))
    with pytest.raises(ValueError, match="did not advance"):
        store(11, "b")
    with pytest.raises(ValueError, match="Stale"):
        store(11, when=now + timedelta(days=2))
    folder = tmp_path / "data/processed"
    file = next((folder / "fallback").glob("*.parquet"))
    assert "published_utc" not in read_backup(file, tmp_path)
    with duckdb.connect(str(folder / "stations.duckdb"), read_only=True) as db:
        assert db.execute("SELECT count(*) FROM snapshots").fetchone() == (10,)
    raw = next((tmp_path / "data/raw/fallback").glob("*.csv"))
    raw.write_bytes(b"corrupted")
    with pytest.raises(ValueError, match="changed"):
        read_backup(file, tmp_path)


def dated_example(n):
    rows = list(csv.DictReader(io.StringIO(example(n).decode())))
    output = io.StringIO()
    writer = csv.DictWriter(output, HEADER)
    writer.writeheader()
    for row in rows:
        row["forecourts.price_submission_timestamp.E10"] = "Sat Dec 12 2026 15:59:00 GMT+0000 (UTC)"
        writer.writerow(row)
    return output.getvalue().encode()


def test_only_access_failures_trigger_backup(monkeypatch):
    from rf import collector, fallback

    def unavailable():
        raise collector.PortalUnavailable("HTTP 403")

    monkeypatch.setattr(collector, "public_csv", unavailable)
    monkeypatch.setattr(fallback, "recover", lambda: 10)
    assert collector.collect() == 10

    def malformed():
        raise ValueError("Invalid publication time")

    monkeypatch.setattr(collector, "public_csv", malformed)
    with pytest.raises(ValueError, match="Invalid publication time"):
        collector.collect()


def test_wrong_git_blob_rejected(monkeypatch):
    from rf import fallback
    from types import SimpleNamespace

    replies = iter([
        SimpleNamespace(json=lambda: [{"sha": "a" * 40, "commit": {
            "committer": {"date": "2026-12-12T16:00:00Z"}}}]),
        SimpleNamespace(json=lambda: {"size": 3, "sha": "b" * 40}),
        SimpleNamespace(content=b"abc"),
    ])
    monkeypatch.setattr(fallback, "fetch", lambda url: next(replies))
    with pytest.raises(ValueError, match="Git revision"):
        fallback.latest_file()


def test_publication_clock_handles_british_summer_time():
    from rf.collector import publication_utc

    assert publication_utc("12 July 2026 at 04:00 PM").isoformat() == "2026-07-12T15:00:00+00:00"
    assert publication_utc("12 December 2026 at 04:00 PM").hour == 16
    for label in ("29 March 2026 at 01:30 AM", "25 October 2026 at 01:30 AM"):
        with pytest.raises(ValueError, match="portal time"):
            publication_utc(label)
