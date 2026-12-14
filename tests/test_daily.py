"""Offline checks of the daily API and separate archive workflow."""
from datetime import datetime, timezone
import json

import pytest

from rf import daily


@pytest.fixture
def capture(monkeypatch):
    calls = []

    def collect(root, *, stamp):
        calls.append(stamp)
        folder = root / "data/raw/api-pilot" / stamp
        folder.mkdir(parents=True)
        now = datetime.strptime(stamp, "%Y%m%dT%H%M%S%fZ").replace(tzinfo=timezone.utc)
        summary = dict(station_ids=1, price_ids=1, latest_update=now.isoformat())
        (folder / "download.json").write_text(json.dumps(summary))
        (folder / "sources.md").write_text("fixture")
        for feed in daily.fuel_api.FEEDS:
            (folder / f"{feed}-001.json").write_text('[{"node_id":"one"}]')
        return summary

    monkeypatch.setattr(daily.fuel_api, "collect", collect)
    monkeypatch.setattr(daily, "archive", lambda root: {"one"})
    return calls


def test_two_checks_one_capture(tmp_path, capture):
    assert daily.run(tmp_path)
    assert daily.run(tmp_path)
    assert len(capture) == 1


def test_uk_day_gap_and_tamper(tmp_path, capture):
    start = datetime(2026, 6, 1, 23, 30, tzinfo=timezone.utc)
    for n in range(14):
        folder, _ = daily.official(tmp_path, start + n * daily.DAY)
    end = start.date() + 14 * daily.DAY
    assert daily.streak(tmp_path, end) == 14
    daily.official(tmp_path, start + 15 * daily.DAY)
    assert daily.streak(tmp_path, end + 2 * daily.DAY) == 1
    (folder / "prices-001.json").write_text("changed")
    with pytest.raises(ValueError, match="Changed capture"):
        daily.streak(tmp_path, end)


def test_failed_api_falls_back_and_retries(tmp_path, capture, monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(daily, "archive", lambda root: calls.append(True) or {"one"})
    def fail(*args, **kwargs):
        raise RuntimeError("sensitive")
    with monkeypatch.context() as m:
        m.setattr(daily.fuel_api, "collect", fail)
        assert not daily.run(tmp_path)
    assert calls == [True]
    assert not list(tmp_path.rglob("*.json"))
    assert "sensitive" not in capsys.readouterr().out
    assert daily.run(tmp_path)
    assert len(capture) == 1


def test_archive_failure_preserves_official(tmp_path, capture, monkeypatch):
    def fail(root):
        raise ValueError()
    with monkeypatch.context() as m:
        m.setattr(daily, "archive", fail)
        assert not daily.run(tmp_path)
    assert daily.run(tmp_path)
    assert len(capture) == 1
