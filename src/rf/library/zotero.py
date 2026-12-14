"""Export selected Zotero Desktop metadata into a private, reviewable intake file."""
import csv
from contextlib import contextmanager
from io import StringIO
from pathlib import Path
import re
import sys

from .catalog import doi, sha


def dependencies():
    local = Path(__file__).resolve().parents[3]/".venv-cache/library-integration"
    if local.is_dir() and str(local) not in sys.path:
        sys.path.append(str(local))
    try:
        import httpx2
        from pyzotero import Zotero
    except ImportError:
        raise ValueError("Install the optional library-integration packages first") from None
    return httpx2, Zotero


PROJECT = "UK Fuel Market Economics"


def project_file(root):
    return root / "Metadata" / "zotero-collection.txt"


def collection_key(collection):
    key = collection.upper()
    if not re.fullmatch("[A-Z0-9]{8}", key):
        raise ValueError("Expected one eight-character personal collection key")
    return key


@contextmanager
def desktop(path, transport):
    http, Zotero = dependencies()

    def local_only(req):
        if (req.method != "GET" or req.url.scheme != "http" or req.url.host != "127.0.0.1"
                or req.url.port != 23119 or req.url.path != path):
            raise ValueError("Refusing unexpected Zotero endpoint")

    with http.Client(transport=transport, trust_env=False, follow_redirects=False, timeout=8,
                     event_hooks={"request": [local_only]}) as client:
        yield Zotero(0, "user", local=True, client=client)


def check_project(root, bind=None, *, transport=None):
    """Verify the configured collection without retrieving item contents."""
    config = project_file(root)
    if bind is None and not config.is_file():
        raise ValueError("First run zotero-link with the project collection key")
    key = collection_key(bind if bind is not None else config.read_text(encoding="ascii").strip())
    with desktop(f"/api/users/0/collections/{key}", transport) as z:
        try:
            result = z.collection(key)
        except Exception:
            raise ValueError("Check Zotero Desktop is open, local API enabled and collection available.") from None
    if not isinstance(result, dict) or result.get("key") != key:
        raise ValueError("Unexpected Zotero collection response")
    data = result.get("data", {})
    if data.get("name", "").strip().casefold() != PROJECT.casefold() or data.get("parentCollection"):
        raise ValueError("Expected the top-level project collection " + PROJECT)
    count = result.get("meta", {}).get("numItems")
    if type(count) is not int or count < 0:
        raise ValueError("Invalid Zotero item count")
    if bind is not None:
        if config.exists():
            if config.read_text(encoding="ascii").strip() != key:
                raise ValueError("Refusing to replace an existing project link")
        else:
            with config.open("x", encoding="ascii") as stream:
                stream.write(key + "\n")
    return key, count


def snapshot(root, collection=None, *, transport=None):
    key = (check_project(root, transport=transport)[0] if collection is None
           else collection_key(collection))
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(["report_id", "doi", "title", "authors", "year"])
    seen = set()
    position = 0
    with desktop(f"/api/users/0/collections/{key}/items/top", transport) as z:
        while True:
            try:
                records = z.collection_items_top(key, start=position, limit=100)
            except Exception:
                raise ValueError("Desktop lookup failed. Check Zotero, local API consent and collection key.") from None
            if not isinstance(records, list):
                raise ValueError("Unexpected Zotero response")
            for item in records:
                data = item["data"]
                if data["itemType"] in ("attachment", "note", "annotation"):
                    continue
                item_id = item["key"]
                if key not in data.get("collections", []) or item_id in seen:
                    raise ValueError("Unexpected item membership or changing collection")
                seen.add(item_id)
                names = [(a.get("name") or ", ".join(filter(None, [a.get("lastName"), a.get("firstName")])))
                         for a in data.get("creators", []) if a.get("creatorType") == "author"]
                year = re.search(r"\b\d{4}\b", data.get("date", ""))
                writer.writerow(["Z_"+item_id, doi(data.get("DOI", "")), data.get("title", ""),
                                 "|".join(names), year[0] if year else ""])
            position += len(records)
            if len(records) < 100:
                break
    body = buf.getvalue().encode("utf-8")
    target = root/"Metadata"/f"zotero-{key}-{sha(body)[:16]}.csv"
    if target.exists():
        if target.read_bytes() != body:
            raise ValueError("Prior snapshot modified")
    else:
        with target.open("xb") as f:
            f.write(body)
    return target
