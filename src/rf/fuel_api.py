"""Read-only Fuel Finder API collection. Keep unreviewed batches isolated."""
from datetime import datetime, timezone
import json
import math
from time import sleep

import requests

from rf.provenance import REPO_ROOT, record_source, sha256

BASE = "https://www.fuel-finder.service.gov.uk/api/v1"
FEEDS = {"prices": "/pfs/fuel-prices", "stations": "/pfs"}


class PilotError(Exception):
    """Public-safe failure description."""


def credentials(path):
    found = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.partition("=")
        key = key.strip()
        if key not in ("FUEL_FINDER_CLIENT_ID", "FUEL_FINDER_CLIENT_SECRET"):
            continue
        name = key.removeprefix("FUEL_FINDER_").lower()
        value = value.strip()
        if len(value) >= 2 and value[0] in "'\"" and value[-1] == value[0]:
            value = value[1:-1]
        if not sep or not value.strip() or name in found:
            raise PilotError("Check the two Fuel Finder settings in .env")
        found[name] = value
    if len(found) != 2:
        raise PilotError("Missing Fuel Finder settings")
    return found


def request(session, method, url, stage, *, end_allowed=False, **kwargs):
    try:
        reply = session.request(method, url, timeout=(10, 50), allow_redirects=False, **kwargs)
    except requests.RequestException:
        raise PilotError(f"{stage} network error") from None
    if end_allowed and reply.status_code == 404:
        return None, None
    if reply.status_code != 200:
        raise PilotError(f"{stage} HTTP {reply.status_code}")
    try:
        return reply.json(), reply.content
    except ValueError:
        raise PilotError(f"{stage} invalid JSON") from None


def authenticate(session, path):
    obj, _ = request(session, "POST", BASE + "/oauth/generate_access_token",
                     "Token request", json=credentials(path))
    data = obj.get("data") if isinstance(obj, dict) else None
    token = data.get("access_token") if isinstance(data, dict) else None
    if not isinstance(token, str) or not token.strip() or obj.get("success") is not True:
        raise PilotError("Unexpected token response")
    return token


def download(session, token, feed, folder):
    ids = set()
    for batch in range(1, 41):
        sleep(1)
        url = f"{BASE}{FEEDS[feed]}?batch-number={batch}"
        label = f"{feed} batch {batch}"
        rows, raw = request(session, "GET", url, label, end_allowed=batch > 1,
                            headers={"Authorization": "Bearer " + token})
        if raw is None:
            return ids
        if not isinstance(rows, list) or not rows:
            raise PilotError(f"{label} expected a nonempty list")
        for row in rows:
            node = row.get("node_id") if isinstance(row, dict) else None
            if not isinstance(node, str) or not node.strip() or node in ids:
                raise PilotError(f"{label} missing or duplicate ID")
            if feed == "prices" and not isinstance(row.get("fuel_prices"), list):
                raise PilotError(f"{label} missing prices list")
            ids.add(node)
        path = folder / f"{feed}-{batch:03d}.json"
        with path.open("xb") as out:
            out.write(raw)
        record_source(path, url, "Fuel Finder API, private review",
                      notes="Retrieval time only", sources_md=folder / "sources.md")
    raise PilotError(f"{feed} exceeded pilot batch limit")


def check_prices(rows, now):
    seen = set()
    latest = None
    for row in rows:
        for entry in row["fuel_prices"]:
            if not isinstance(entry, dict):
                raise PilotError("Invalid price object")
            grade, price = entry.get("fuel_type"), entry.get("price")
            if not isinstance(grade, str) or not grade.strip() or grade in seen:
                raise PilotError("Duplicate or missing grade")
            seen.add(grade)
            if type(price) not in (int, float) or not math.isfinite(price):
                raise PilotError("Invalid price value")
            for field in ("price_last_updated", "price_change_effective_timestamp"):
                try:
                    value = datetime.fromisoformat(entry.get(field, ""))
                except (TypeError, ValueError):
                    raise PilotError("Invalid price timestamp") from None
                if value.tzinfo is None or value > now:
                    raise PilotError("Future or timezone-naive price timestamp")
                if field == "price_last_updated" and (latest is None or value > latest):
                    latest = value
        seen.clear()
    return latest


def review(folder, reference, now):
    """Check saved bytes against their log and a prior official CSV."""
    from rf.collector import ID, MAX_AGE, MIN_RETAINED, parse_snapshot

    old = set(parse_snapshot(reference.read_bytes())[ID])
    log = (folder / "sources.md").read_text(encoding="utf8").splitlines()
    sites, prices = {}, set()
    latest = None
    for feed in FEEDS:
        for batch, path in enumerate(sorted(folder.glob(f"{feed}-*.json")), 1):
            digest = sha256(path)
            if path.name != f"{feed}-{batch:03d}.json" or not any(
                    path.name in line and digest in line for line in log):
                raise PilotError("Missing or altered API batch")
            rows = json.loads(path.read_bytes())
            if feed == "stations":
                sites.update({row["node_id"]: row.get("temporary_closure") for row in rows})
            else:
                prices.update(row["node_id"] for row in rows if row["fuel_prices"])
                stamp = check_prices(rows, now)
                if stamp and (latest is None or stamp > latest):
                    latest = stamp
    if not latest or now - latest > MAX_AGE:
        raise PilotError("Stale or missing submission activity")
    if not prices.issubset(sites) or len(prices & old) < MIN_RETAINED * len(old):
        raise PilotError("Station coverage failed")
    missing = sites.keys() - prices
    return dict(price_ids=len(prices), station_ids=len(sites), matched_ids=len(prices),
                without_prices=len(missing), temporary_without_prices=sum(
                    sites[node] is True for node in missing),
                reference_sha256=sha256(reference), retained_ids=len(old & sites.keys()),
                latest_update=latest.isoformat())


def collect(root=REPO_ROOT, *, stamp=None):
    with requests.Session() as session:
        token = authenticate(session, root / ".env")
        print("Token accepted", flush=True)
        stamp = stamp or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        folder = root / "data/raw/api-pilot" / stamp
        folder.mkdir(parents=True, exist_ok=False)
        download(session, token, "prices", folder)
        download(session, token, "stations", folder)
        reference = max((root / "data/raw").glob("fuel_finder_*.csv"), default=None)
        if reference is None:
            raise PilotError("No official CSV baseline")
        reference_hash = sha256(reference)
        if not any(reference.name in line and reference_hash in line for line in
                   (root / "docs/SOURCES.md").read_text(encoding="utf8").splitlines()):
            raise PilotError("Unverified official CSV reference")
        summary = review(folder, reference, datetime.now(timezone.utc))
        with (folder / "download.json").open("x", encoding="utf8") as out:
            json.dump(summary, out)
        return summary


if __name__ == "__main__":
    try:
        print(collect())
    except PilotError as exc:
        raise SystemExit(str(exc)) from None
    except (ValueError, OSError):
        raise SystemExit("Check local pilot files and environment") from None
