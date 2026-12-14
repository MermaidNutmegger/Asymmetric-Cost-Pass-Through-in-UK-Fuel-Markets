"""Explicit DOI lookups only. Never use browser cookies, .netrc or a library proxy."""
from datetime import date, datetime, timezone
from uuid import uuid4
import csv
import io
import ipaddress
import json
import os
import re
import socket
import time
from urllib.parse import quote, urlsplit

import requests

from .catalog import doi, location, sha, transaction
from .history import observe

MAX_PDF = 48 * 1024**2
HOST = re.compile(r"[a-z0-9.-]+\.[a-z]{2,63}")


def discover(root, query, limit, *, pages=1, reviewer="local"):
    """Explicit, capped pages. Each attempt gets a receipt, even if it fails."""
    if not query.strip() or not reviewer.strip() or not 1 <= limit <= 100 or not 1 <= pages <= 100:
        raise ValueError("Specify a public query, reviewer, page and result caps (1–100)")
    params = {"search": query, "per_page": limit,
              "select": "id,doi,title,publication_year,authorships"}
    name = "search-"+date.today().isoformat()+"-"+uuid4().hex
    base = root/"Metadata"/name
    receipt = dict(run_id=name, provider="OpenAlex", adapter="openalex-v2", reviewer=reviewer,
                   date=date.today().isoformat(), started=datetime.now(timezone.utc).isoformat(),
                   parameters=params, page_cap=pages, pages=[], captured=0, status="started")
    dest = base.with_suffix(".json")
    with dest.open("x", encoding="utf-8") as f:
        json.dump(receipt, f, indent=2)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["report_id", "doi", "title", "authors", "year", "url"])
    seen = {}
    try:
        for page in range(1, pages+1):
            item = {"page": page, "status": "requested"}
            receipt["pages"].append(item)
            status, data = get("https://api.openalex.org/works", dict(params, page=page), 8*1024**2)
            item.update(status=status, response_hash=sha(data))
            if status != "ok":
                raise ValueError("Search response " + status)
            payload = json.loads(data)
            rows, total = payload["results"], payload["meta"]["count"]
            if type(total) is not int or total < 0 or not isinstance(rows, list) or len(rows) > limit:
                raise ValueError("Unexpected search size")
            receipt.setdefault("reported", total)
            item.update(reported=total, returned=len(rows), duplicates=0)
            for work in rows:
                key = work["id"].rsplit("/", 1)[-1]
                if not re.fullmatch(r"W[0-9]+", key):
                    raise ValueError("Unexpected OpenAlex identifier")
                if not doi(work.get("doi") or "") and not (work.get("title") or "").strip():
                    raise ValueError("Missing both title and DOI")
                if key in seen:
                    if seen[key] != work:
                        raise ValueError("Record changed during search")
                    item["duplicates"] += 1
                    continue
                seen[key] = work
                authors = "|".join(a["author"]["display_name"] or "" for a in work.get("authorships", []))
                writer.writerow(["OA_"+key, doi(work.get("doi") or ""), work.get("title"), authors,
                                 work.get("publication_year"), "https://openalex.org/"+key])
            if len(rows) < limit or page * limit >= total:
                break
            if page < pages:
                time.sleep(1.1)
        state = "reported_count_reached" if len(seen) == total else "partial"
        if any(p["reported"] != total or p["duplicates"] for p in receipt["pages"]):
            state = "check_pagination"
        body = out.getvalue().encode("utf-8")
        with base.with_suffix(".csv").open("xb") as f:
            f.write(body)
        receipt.update(status=state, captured=len(seen), csv_hash=sha(body))
        return name
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
        receipt["error"] = type(exc).__name__
        raise ValueError(f"Search failed. See {name}.json") from None
    finally:
        if receipt["status"] == "started":
            receipt["status"] = "incomplete"
        receipt["finished"] = datetime.now(timezone.utc).isoformat()
        tmp = base.with_suffix(".tmp")
        with tmp.open("x", encoding="utf-8") as f:
            json.dump(receipt, f, indent=2)
        tmp.replace(dest)


def lookup_url(provider, identifier):
    suffix = quote(identifier, safe="/")
    if provider == "crossref":
        return "https://api.crossref.org/works/" + suffix, {}
    if provider == "openalex":
        return "https://api.openalex.org/works/https://doi.org/" + suffix, {"select":
            "doi,title,publication_year,locations,referenced_works,is_retracted"}
    if provider == "unpaywall" and os.getenv("UNPAYWALL_EMAIL"):
        return "https://api.unpaywall.org/v2/" + suffix, {"email": os.environ["UNPAYWALL_EMAIL"]}
    raise ValueError("Unknown provider or missing opt-in email for Unpaywall")


def get(url, params, limit):
    """Use one fresh session per request. No automated redirects, logins or retries."""
    with requests.Session() as session:
        session.trust_env = False
        with session.get(url, params=params, timeout=(8, 30), stream=True, allow_redirects=False,
                         headers={"User-Agent": "FuelResearchLibrary/1.0"}) as response:
            if response.status_code != 200:
                return f"http_{response.status_code}", b""
            data = bytearray()
            for chunk in response.iter_content(65536):
                if len(data) + len(chunk) > limit:
                    raise ValueError("Size limit exceeded")
                data.extend(chunk)
            return "ok", bytes(data)


def apply_metadata(db, key, provider, identifier, payload, digest=None):
    record = payload["message"] if provider == "crossref" else payload
    if doi(record.get("DOI") or record.get("doi") or "") != identifier:
        raise ValueError("DOI mismatch")
    title = record.get("title") or ""
    if isinstance(title, list):
        title = title[0]
    fields = {"title": title, "doi": identifier, "year": str(record.get("publication_year") or "")}
    flags = []
    if record.get("is_retracted") is True:
        flags.append("retraction")
    if record.get("update-to") or record.get("updated-by"):
        flags.append("publication_update")
        fields["update_notice"] = json.dumps([record.get("update-to"), record.get("updated-by")])
    if provider == "crossref":
        names = [" ".join(filter(None, [a.get("family"), a.get("given")])).strip() or a.get("name", "")
                 for a in record.get("author", [])]
        year = record.get("issued", {}).get("date-parts", [[""]])[0][0]
        fields.update(authors="|".join(names), year=str(year))
    if not observe(db, key, identifier, provider, digest or sha(json.dumps(payload).encode()),
                   0, fields, flags=flags):
        return
    if provider == "crossref":
        for ref in record.get("reference", []):
            if ref.get("DOI"):
                try:
                    other = doi(ref["DOI"])
                except ValueError:
                    continue
                db.execute("INSERT OR IGNORE INTO citations VALUES (?,?,?)", [key, other, provider])
    else:
        for ref in record.get("referenced_works", []):
            db.execute("INSERT OR IGNORE INTO citations VALUES (?,?,?)", [key, ref, provider])
        for loc in record.get("locations", record.get("oa_locations", [])):
            if provider == "openalex" and loc.get("is_oa") is not True:
                continue
            direct = loc.get("pdf_url") or loc.get("url_for_pdf")
            landing = loc.get("landing_page_url") or loc.get("url_for_landing_page") or loc.get("url")
            for url, is_pdf in ((direct, True), (landing, False)):
                location(db, key, provider, url, loc.get("version"), loc.get("license"), is_pdf)


def lookup(db, provider, limit, refresh=False):
    lookup_url(provider, "probe")
    rows = db.execute("""SELECT id,doi FROM reports WHERE doi IS NOT NULL AND
        (? OR NOT EXISTS (SELECT 1 FROM lookups WHERE report_id=reports.id AND provider=?))
        ORDER BY id LIMIT ?""", [refresh, provider, limit]).fetchall()
    for key, identifier in rows:
        url, params = lookup_url(provider, identifier)
        digest = ""
        try:
            status, data = get(url, params, 8*1024**2)
            if status == "ok":
                digest = sha(data)
                with transaction(db):
                    apply_metadata(db, key, provider, identifier, json.loads(data), digest)
        except requests.RequestException:
            status = "network_error"
        except (ValueError, KeyError, TypeError, IndexError, AttributeError):
            status = "invalid_response"
        db.execute("INSERT INTO lookups VALUES (?,?,?,?,DEFAULT)", [key, provider, status, digest])
        if status in ("http_403", "http_429", "http_401", "network_error") or status.startswith("http_5"):
            break
        time.sleep(1.1)


def policies(path):
    """Exact host and exact licence pairs with a dated local justification."""
    rules = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        if reader.fieldnames != ["hostname", "licence", "authority", "expires"]:
            raise ValueError("Incorrect permission header")
        for row in reader:
            host, licence = row["hostname"], row["licence"]
            if (not HOST.fullmatch(host) or not licence or licence.lower() in {"unknown", "na", "nr"}
                    or not row["authority"].startswith("https://") or (host, licence) in rules):
                raise ValueError("Invalid or duplicate permission")
            if date.fromisoformat(row["expires"]) >= date.today():
                rules[host, licence] = row["authority"]
    return rules


def permitted(url, licence, rules):
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.port not in (443, None) or parsed.username is not None
            or parsed.password is not None or parsed.fragment or "\\" in url
            or not HOST.fullmatch(parsed.hostname or "")):
        return None
    return rules.get((parsed.hostname, licence))


def public_host(url):
    addresses = socket.getaddrinfo(urlsplit(url).hostname, 443, type=socket.SOCK_STREAM)
    return bool(addresses) and all(ipaddress.ip_address(entry[4][0]).is_global for entry in addresses)
