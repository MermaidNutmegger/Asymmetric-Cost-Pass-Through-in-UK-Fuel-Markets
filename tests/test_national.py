from io import StringIO

import pandas as pd
import pytest

from rf.national import holidays, pump_links, read_brent, read_fx, read_pumps


def test_asset_link_discovery():
    base = "https://assets.publishing.service.gov.uk/media/"
    old, new = base + "2003_2017.csv", base + "2018.csv"
    links = f'<a href="{new}"><a href="{old}"><a href="{old}">'
    assert pump_links(links) == (old, new)
    with pytest.raises(ValueError):
        pump_links(links + f'<a href="{base}2018b.csv">')


def test_week_coverage_preserves_tuesday():
    def csv(day):
        petrol = "ULSP (Ultra low sulphur unleaded petrol)"
        diesel = "ULSD (Ultra low sulphur diesel)"
        fields = [f"{fuel} {measure}" for measure in (
            "Pump price in pence/litre", "Duty rate in pence/litre", "VAT percentage rate"
        ) for fuel in (petrol, diesel)]
        return StringIO("Date," + ",".join(fields) + f"\n{day},120,130,50,50,20,20\n")

    result = read_pumps(csv("18/08/2003"), csv("26/08/2003"))
    assert result.loc["2003-08-25", "date"] == pd.Timestamp("2003-08-26")
    for bad in ("19/08/2003", "01/09/2003"):
        with pytest.raises(ValueError):
            read_pumps(csv("18/08/2003"), csv(bad))


def test_brent_blank_preserves_weekday_and_year_rollover():
    cells = "".join(f"<td class='B3'>{v}</td>" for v in ("20", "", "22", "23", "24"))
    html = ("Europe Brent Spot Price FOB (Dollars per Barrel)"
            "<td class='B6'>&nbsp;2024 Dec-30 to Jan- 3</td>" + cells + "</tr>")
    series = read_brent(html)
    assert series.loc["2025-01-01"] == 22
    assert pd.Timestamp("2024-12-31") not in series.index
    with pytest.raises(ValueError):
        read_brent(html.replace("<td class='B3'></td>", ""))


def test_fx_column_and_direction():
    assert read_fx(StringIO("DATE,XUDLUSS\n03 Jan 2023,1.25")).iloc[0] == 1.25
    for value in ("DATE,OTHER\n03 Jan 2023,1", "DATE,XUDLUSS\n03 Jan 2023,0"):
        with pytest.raises(ValueError):
            read_fx(StringIO(value))


def test_official_calendar_overrides_forecast_year(tmp_path):
    older = StringIO("uk_bank_holidays\n2020-01-01\n2022-05-30")
    new = tmp_path / "calendar.json"
    new.write_text('{"england-and-wales":{"events":[{"date":"2022-06-02"}]}}')
    days = holidays(older, new)
    assert list(days) == [pd.Timestamp("2020-01-01"), pd.Timestamp("2022-06-02")]

def test_download_writes_exact_body_and_log(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from rf import national
    from rf.provenance import record_source, sha256

    log = tmp_path / "sources.md"
    monkeypatch.setattr(national, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(national, "record_source",
                        lambda *a, **kw: record_source(*a, sources_md=log, **kw))
    response = SimpleNamespace(url="https://example.org/data", content=b"abc",
                               raise_for_status=lambda: None)
    monkeypatch.setattr(national.requests, "get", lambda *a, **kw: response)
    raw = national.download("test", response.url, "fixture")
    assert raw.read_bytes() == b"abc"
    assert response.url in log.read_text() and sha256(raw) in log.read_text()


def test_frozen_fx_edition_and_log(tmp_path):
    from rf.national import EDITIONS, raw_file

    # Private 2 Dec 2002 to 10 Dec 2026 series logged in docs/SOURCES.md.
    assert EDITIONS["fx"]["sha256"] == "e4ffe2056e0b09fa946e4975a3dc9d7f9d5afbcf94815f1a6160055771639694"
    raw = tmp_path / "data/raw"
    raw.mkdir(parents=True)
    (raw / "fx_20261212T000000Z.csv").write_bytes(b"revised")
    with pytest.raises(FileNotFoundError, match="pinned"):
        raw_file("fx", tmp_path)


def test_desnz_peaks_offline(monkeypatch, tmp_path):
    from datetime import date
    from rf.replication import peaks
    from rf.national import raw_file
    import shutil

    for folder in ("fixtures/desnz", "docs"):
        shutil.copytree(folder, tmp_path / folder)
    monkeypatch.setattr("rf.replication.raw_file", lambda name: raw_file(name, tmp_path))
    assert peaks() == {"petrol": (date(2022, 7, 4), 106.675),
                       "diesel": (date(2026, 10, 12), 113.750)}


def test_eia_script_changes_do_not_mask_price_changes(tmp_path):
    from rf.national import eia_digest
    page = tmp_path / "page.htm"
    table = ("Europe Brent Spot Price FOB (Dollars per Barrel)"
             "<td class='B6'>2026 Jan-05</td>" + "<td class='B3'>72.1</td>" * 5 + "</tr>")
    page.write_text(table)
    digest = eia_digest("brent", page)
    page.write_text("<script>1</script>" + table)
    assert eia_digest("brent", page) == digest
    page.write_text(table.replace("72.1", "72.2", 1))
    assert eia_digest("brent", page) != digest


def test_eia_frozen_window_and_provenance(tmp_path, monkeypatch):
    from rf.national import EDITIONS, eia_digest, raw_file
    from rf.provenance import sha256

    def week(label, values):
        cells = "".join(f"<td class='B3'>{v}</td>" for v in values)
        return f"<td class='B6'>{label}</td>{cells}</tr>"

    path = tmp_path / "data/raw/brent_20261222T000000Z.html"
    path.parent.mkdir(parents=True)
    log = tmp_path / "docs/SOURCES.md"
    log.parent.mkdir()
    title = "Europe Brent Spot Price FOB (Dollars per Barrel)"
    path.write_text(title + week("2026 Dec-07", [71, 72, "", "", ""]))
    monkeypatch.setitem(EDITIONS["brent"], "series_sha256", eia_digest("brent", path))
    extra = week("2026 Dec-14", [90] * 5)
    path.write_text(title + week("2026 Dec-07", [71, 72, 73, 74, 75]) + extra)
    log.write_text("")
    with pytest.raises(ValueError, match="Unlogged"):
        raw_file("brent", tmp_path)
    log.write_text(f"| {path.name} | {sha256(path)} |")
    assert raw_file("brent", tmp_path) == path
    assert read_brent(path.read_text()).tolist() == [71., 72.]
    path.write_text(title + week("2026 Dec-07", [71, 99, 73, 74, 75]) + extra)
    log.write_text(f"| {path.name} | {sha256(path)} |")
    with pytest.raises(FileNotFoundError):
        raw_file("brent", tmp_path)


@pytest.mark.parametrize("name,first,later,change", [
    ("cpi", "CDID,D7BT\n2026 OCT,123\n", "2026 NOV,126\n", "123"),
    ("bank_holidays", "uk_bank_holidays\n2019-01-01\n", "2027-01-01\n", "2019"),
    ("gov_holidays", "2026-01-01", "2027-01-01", "2026"),
])
def test_digest_limits(tmp_path, name, first, later, change):
    from rf.national import window_digest
    import json
    path = tmp_path / "source"

    def digest(row, extra=""):
        if name == "gov_holidays":
            events = [{"date": d} for d in (row, extra) if d]
            path.write_text(json.dumps({"england-and-wales": {"events": events}}))
        else:
            path.write_text(row + extra)
        return window_digest(name, path)

    expected = digest(first)
    assert digest(first, later) == expected
    assert digest(first.replace(change, str(int(change) - 1)), later) != expected
