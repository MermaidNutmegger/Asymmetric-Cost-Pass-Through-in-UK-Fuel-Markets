"""Download national series from official publishers into immutable, dated files."""
from datetime import datetime, timedelta, timezone
import csv
import hashlib
import re
import json
from pathlib import Path

import pandas as pd
import csv
import hashlib
import requests

from rf.provenance import REPO_ROOT, record_source, sha256

# Publisher links and licences checked in docs/SOURCES.md. Include the month
# before 2003 so a trailing cost window can be built at the start of the sample.
PUMP_PAGE = "https://www.gov.uk/government/statistics/weekly-road-fuel-prices"
BRENT = "https://www.eia.gov/dnav/pet/hist/rbrted.htm"
FX = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp"
      "?csv.x=yes&Datefrom=01/Dec/2002&Dateto=now&SeriesCodes=XUDLUSS&CSVF=TN"
      "&UsingCodes=Y&VPD=Y&VFD=N")


# US EIA daily New York Harbor series. See docs/SOURCES.md for grade limitations.
PRODUCTS = {
    "gasoline": ("EER_EPMRU_PF4_Y35NY_DPGD", "New York Harbor Conventional Gasoline Regular Spot Price FOB"),
    "ulsd": ("EER_EPD2DXL0_PF4_Y35NY_DPGD", "New York Harbor Ultra-Low Sulfur No 2 Diesel Spot Price"),
}


def download_products():
    """Collect both core refined benchmarks without substituting retail prices."""
    return [download(name, f"https://www.eia.gov/dnav/pet/hist/{code}.htm",
                     "EIA reuse terms, private analysis", "html")
            for name, (code, _) in PRODUCTS.items()]


def pump_links(html):
    """Find the two CSVs afresh. The publisher changes asset URLs on updates."""
    links = re.findall(r'href="(https://assets.publishing.service.gov.uk/media/[^"]+\.csv)"', html)
    older = {url for url in links if "2003" in url and "2017" in url}
    newer = {url for url in links if "2018" in url}
    if len(older) != 1 or len(newer) != 1 or older & newer:
        raise ValueError("Expected one DESNZ CSV for each period")
    return older.pop(), newer.pop()


def download(name, url, licence, extension="csv"):
    """Record the URL returned by the publisher immediately after saving bytes."""
    response = requests.get(url, timeout=60, headers={
        "User-Agent": "Rockets-and-Feathers/0.1 (academic research, https://github.com/MermaidNutmegger/Rockets-Feathers)"
    })
    response.raise_for_status()
    stamp = datetime.now(timezone.utc)
    path = REPO_ROOT / "data/raw" / f"{name}_{stamp:%Y%m%dT%H%M%SZ}.{extension}"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(response.content)
    record_source(path, response.url, licence, retrieved=stamp)
    return path


def download_national():
    """Retrieve weekly retail prices, daily Brent spot prices and daily USD per GBP."""
    page = requests.get(PUMP_PAGE, timeout=60)
    page.raise_for_status()
    older, newer = pump_links(page.text)
    return [
        download("pump_2003", older, "DESNZ OGL v3.0"),
        download("pump_2018", newer, "DESNZ OGL v3.0"),
        download("brent", BRENT, "EIA reuse terms, see above", "html"),
        download("fx", FX, "Bank of England Database terms, private analysis"),
        download("bank_holidays", "https://cityobservatory.birmingham.gov.uk/api/explore/v2.1/catalog/datasets/uk-bank-holidays/exports/csv",
                 "Birmingham City Council OGL v3.0"),
        download("gov_holidays", "https://www.gov.uk/bank-holidays.json", "GOV.UK OGL v3.0", "json"),
    ]

def read_pumps(older, newer):
    """Keep source dates and assign a distinct Monday key for week coverage."""
    frames = [pd.read_csv(file, encoding="utf-8-sig") for file in (older, newer)]
    expected = ["Date"]
    for measure in ("Pump price in pence/litre", "Duty rate in pence/litre", "VAT percentage rate"):
        for fuel in ("ULSP (Ultra low sulphur unleaded petrol)", "ULSD (Ultra low sulphur diesel)"):
            expected.append(f"{fuel} {measure}")
    if any(list(frame.columns) != expected for frame in frames):
        raise ValueError("DESNZ columns changed")
    prices = pd.concat(frames, ignore_index=True)
    prices.columns = ["date", "petrol", "diesel", "duty_p", "duty_d", "vat_p", "vat_d"]
    prices["date"] = pd.to_datetime(prices.date, format="%d/%m/%Y")
    if prices.isna().any().any() or not prices.date.is_monotonic_increasing:
        raise ValueError("Incomplete or unsorted pump data")
    monday = prices.date - pd.to_timedelta(prices.date.dt.weekday, unit="D")
    prices.index = pd.DatetimeIndex(monday, name="week")
    missing = pd.date_range(monday.min(), monday.max(), freq="W-MON").difference(monday)
    if prices.index.has_duplicates or len(missing):
        raise ValueError(f"Duplicate or missing weeks: {missing}")
    return prices


def read_brent(html):
    return read_eia(html, "Europe Brent Spot Price FOB", "Dollars per Barrel")


def read_eia(html, title, units):
    """Parse the EIA daily table. Blank cells must retain their weekday position."""
    rows = re.findall(r"<td class='B6'>(.*?)</tr>", html, re.S)
    if not rows or title not in html or units not in html:
        raise ValueError("Unexpected EIA series")
    values = {}
    for row in rows:
        label = row.split("</td>")[0].replace("&nbsp;", "").split(" to ")[0]
        monday = datetime.strptime(label.replace("- ", "-"), "%Y %b-%d")
        cells = re.findall(r"<td class='B3'>(.*?)</td>", row)
        if monday.weekday() != 0 or len(cells) != 5:
            raise ValueError("Expected an EIA Monday and five weekday cells")
        for offset, value in enumerate(cells):
            day = monday + timedelta(days=offset)
            if day in values:
                raise ValueError("Duplicate EIA date")
            values[day] = float(value) if value else float("nan")
    return pd.Series(values, name=units).dropna().sort_index().loc[:EIA_END]


def read_fx(path):
    """Read BoE XUDLUSS as US dollars per pound. Reject a swapped series."""
    frame = pd.read_csv(path)
    if list(frame.columns) != ["DATE", "XUDLUSS"]:
        raise ValueError("Unexpected exchange-rate series")
    frame["DATE"] = pd.to_datetime(frame.DATE, format="%d %b %Y")
    result = frame.set_index("DATE").XUDLUSS
    if not result.index.is_unique or result.index.hasnans:
        raise ValueError("Duplicate or missing exchange-rate date")
    if result.empty or result.isna().any() or (result <= 0).any():
        raise ValueError("Invalid exchange rate")
    return result.sort_index()


# Freeze the observation windows as well as the content hashes. Later releases
# must neither change the sample nor shift the historical calendar splice.
EIA_END = "2026-12-08"
CPI_END = pd.Period("2026-10", freq="M")


def monthly_cpi(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))
    if ["CDID", "D7BT"] not in rows:
        raise ValueError("Unexpected deflator")
    monthly = {}
    for key, value in rows:
        if re.fullmatch(r"\d{4} [A-Za-z]{3}", key):
            month = pd.to_datetime(key, format="%Y %b").to_period("M")
            if month <= CPI_END:
                if month in monthly:
                    raise ValueError("Duplicate CPI month")
                monthly[month] = float(value)
    return monthly


def calendar_dates(path, official):
    if official:
        events = json.loads(Path(path).read_text(encoding="utf8"))["england-and-wales"]["events"]
        return pd.DatetimeIndex(event["date"] for event in events)
    return pd.DatetimeIndex(pd.read_csv(path)["uk_bank_holidays"])


def holidays(council, government):
    """Use the UK government's entire available years in preference to projected dates."""
    old = calendar_dates(council, False)
    official = calendar_dates(government, True)
    return old[(old.year >= 2003) & (old.year < 2021)].union(
        official[(official.year >= 2021) & (official.year <= 2026)])


EDITIONS = json.loads(Path(__file__).with_name("editions.json").read_text(encoding="utf8"))


def eia_digest(stem, path):
    """Fingerprint every parsed date and exact float independent of web scripts."""
    html = path.read_text(encoding="latin1")
    series = (read_brent(html) if stem == "brent" else
              read_eia(html, PRODUCTS[stem][1], "Dollars per Gallon"))
    rows = "".join(f"{date:%Y-%m-%d},{float(price).hex()}\n" for date, price in series.items())
    return hashlib.sha256(rows.encode("ascii")).hexdigest()


def window_digest(stem, path):
    """Match only the observations consumed by the frozen research build."""
    if stem == "cpi":
        rows = "".join(f"{m},{value.hex()}\n" for m, value in sorted(monthly_cpi(path).items())
                       if m >= pd.Period("2006-06", freq="M"))
    elif stem in ("gov_holidays", "bank_holidays"):
        official = stem == "gov_holidays"
        start, end = (2021, 2026) if official else (2003, 2020)
        rows = "".join(f"{d:%Y-%m-%d}\n" for d in calendar_dates(path, official).sort_values()
                       if start <= d.year <= end)
    else:
        return eia_digest(stem, path)
    return hashlib.sha256(rows.encode("ascii")).hexdigest()


def raw_file(stem, root=REPO_ROOT):
    """For the frozen sample, accept only the pinned hash and a matching provenance row."""
    files = sorted((root / "data/raw").glob(f"{stem}_????????T??????Z.*"))
    if stem in EDITIONS:
        expected = EDITIONS[stem]["sha256"]
        if stem in ("pump_2003", "pump_2018"):
            files.extend((root / "fixtures/desnz").glob(f"{stem}_*.csv"))
        exact = [p for p in files if sha256(p) == expected]
        if not exact and "series_sha256" in EDITIONS[stem]:
            exact = [p for p in files if window_digest(stem, p) == EDITIONS[stem]["series_sha256"]]
        files = exact
    if not files:
        raise FileNotFoundError(f"Missing pinned national input: {stem}")
    path = files[-1]
    log = (root / "docs/SOURCES.md").read_text(encoding="utf8")
    digest = sha256(path)
    if not any(path.name in line and f"| {digest} |" in line for line in log.splitlines()):
        raise ValueError(f"Unlogged or changed input: {path.name}")
    return path


if __name__ == "__main__":
    for raw in download_national():
        print(raw.name)
