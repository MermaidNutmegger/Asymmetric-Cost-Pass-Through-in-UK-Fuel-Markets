"""One verified API capture per UK day, with a separate archive comparison."""
from datetime import datetime, timedelta, timezone
import json
from zoneinfo import ZoneInfo

from rf import fallback, fuel_api
from rf.collector import ID, MIN_RETAINED
from rf.provenance import REPO_ROOT, sha256

UK = ZoneInfo("Europe/London")
DAY = timedelta(days=1)


def evidence(folder):
    """Bind the completion summary and exact batch inventory to a daily receipt."""
    files = [folder / "download.json", folder / "sources.md"]
    for feed in fuel_api.FEEDS:
        batches = sorted(folder.glob(f"{feed}-*.json"))
        if not batches:
            raise ValueError("Missing feed")
        files.extend(batches)
    return {f.name: sha256(f) for f in files}


def receipt(root, day):
    return root / "data/processed/api-days" / (day.isoformat() + ".json")


def verified(root, day):
    record = json.loads(receipt(root, day).read_bytes())
    stamp = record["capture"]
    started = datetime.strptime(stamp, "%Y%m%dT%H%M%S%fZ").replace(tzinfo=timezone.utc)
    if started.astimezone(UK).date() != day:
        raise ValueError("Wrong capture date")
    folder = root / "data/raw/api-pilot" / stamp
    if record["hashes"] != evidence(folder):
        raise ValueError("Changed capture")
    return folder, json.loads((folder / "download.json").read_bytes())


def streak(root, day):
    count = 0
    while count < 14 and receipt(root, day).exists():
        verified(root, day)
        count += 1
        day -= DAY
    return count


def official(root, now):
    day = now.astimezone(UK).date()
    path = receipt(root, day)
    if path.exists():
        return verified(root, day)
    stamp = now.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    summary = fuel_api.collect(root, stamp=stamp)
    folder = root / "data/raw/api-pilot" / stamp
    if receipt(root, day - DAY).exists():
        _, last = verified(root, day - DAY)
        if datetime.fromisoformat(summary["latest_update"]) <= datetime.fromisoformat(last["latest_update"]):
            raise fuel_api.PilotError("API submission activity did not advance")
        for key in ("station_ids", "price_ids"):
            if summary[key] < MIN_RETAINED * last[key]:
                raise fuel_api.PilotError("API count fell below retention limit")
    record = {"capture": stamp, "hashes": evidence(folder)}
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".part")
    temp.write_text(json.dumps(record), encoding="utf8")
    temp.replace(path)
    return verified(root, day)


def archive(root):
    content, revision, committed, url = fallback.latest_file()
    fallback.preserve(content, revision, committed, url, datetime.now(timezone.utc), root)
    path = root / "data/processed/fallback" / f"archive_{revision}.parquet"
    return set(fallback.read_backup(path, root)[ID])


def run(root=REPO_ROOT):
    now = datetime.now(timezone.utc)
    day = now.astimezone(UK).date()
    ok = True
    folder = None
    try:
        folder, summary = official(root, now)
        print("Official API", day, "stations", summary["station_ids"],
              "priced", summary["price_ids"], "latest UTC",
              datetime.fromisoformat(summary["latest_update"]).astimezone(timezone.utc),
              "verified days towards target", streak(root, day), "/ 14")
        history = sorted(receipt(root, day).parent.glob("????-??-??.json"))
        if len(history) > 1 and not receipt(root, day - DAY).exists():
            print("Official gap before today. Previous receipt", history[-2].stem)
            ok = False
    except Exception as exc:
        # Network libraries may include sensitive request data in their messages.
        print("Official check failed", str(exc) if isinstance(exc, fuel_api.PilotError)
              else type(exc).__name__)
        ok = False
    try:
        ids = archive(root)
        print("Separate archive stations", len(ids))
        if folder is not None:
            sites = {row["node_id"] for p in folder.glob("stations-*.json")
                     for row in json.loads(p.read_bytes())}
            print("Shared IDs", len(sites & ids), "API only", len(sites - ids),
                  "archive only", len(ids - sites))
            if len(sites & ids) < MIN_RETAINED * max(len(sites), len(ids)):
                print("Review station overlap")
                ok = False
    except Exception as exc:
        print("Archive check failed", type(exc).__name__)
        ok = False
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if run() else 1)
