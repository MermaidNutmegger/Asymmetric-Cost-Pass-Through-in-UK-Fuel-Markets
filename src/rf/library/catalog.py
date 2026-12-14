"""An edition has many identifiers and possible copies. Preserve each provenance trail."""
import csv
import hashlib
import io
import json
import re
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import unquote, urlsplit

import duckdb
from . import history

ROOT = Path.home() / "Research Library"
SCHEMA = """
CREATE TABLE IF NOT EXISTS reports (
    id VARCHAR PRIMARY KEY, work_id VARCHAR, doi VARCHAR UNIQUE, citation VARCHAR,
    title VARCHAR, authors VARCHAR, pubyear VARCHAR, version VARCHAR, url VARCHAR);
CREATE TABLE IF NOT EXISTS aliases (
    external_id VARCHAR PRIMARY KEY, report_id VARCHAR REFERENCES reports(id), source_hash VARCHAR);
CREATE TABLE IF NOT EXISTS locations (
    id VARCHAR PRIMARY KEY, report_id VARCHAR REFERENCES reports(id), provider VARCHAR,
    url VARCHAR, version VARCHAR, licence VARCHAR, direct BOOLEAN, seen TIMESTAMP DEFAULT current_timestamp);
CREATE TABLE IF NOT EXISTS lookups (
    report_id VARCHAR, provider VARCHAR, status VARCHAR, digest VARCHAR, checked TIMESTAMP DEFAULT current_timestamp);
CREATE TABLE IF NOT EXISTS citations (
    report_id VARCHAR, identifier VARCHAR, provider VARCHAR, PRIMARY KEY(report_id,identifier,provider));
CREATE TABLE IF NOT EXISTS documents (
    digest VARCHAR PRIMARY KEY, report_id VARCHAR REFERENCES reports(id), source VARCHAR,
    category VARCHAR, edition VARCHAR, pages INTEGER, sparse INTEGER, state VARCHAR,
    basis VARCHAR, created TIMESTAMP DEFAULT current_timestamp);
CREATE TABLE IF NOT EXISTS pages (
    digest VARCHAR REFERENCES documents(digest), page INTEGER, body VARCHAR, PRIMARY KEY(digest,page));
CREATE TABLE IF NOT EXISTS events (
    report_id VARCHAR, action VARCHAR, detail VARCHAR, logged TIMESTAMP DEFAULT current_timestamp);
"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def doi(raw):
    value = raw.strip()
    if value.upper() in ("", "NA", "NR", "PENDING"):
        return None
    if value.lower().startswith(("https://doi.org/", "http://doi.org/", "https://dx.doi.org/")):
        value = unquote(urlsplit(value).path.lstrip("/"))
    value = re.sub(r"^doi:\s*", "", value, flags=re.I).lower()
    if not re.fullmatch(r"10\.\d{4,9}/[^\s\x00-\x1f]+", value) or len(value) > 512:
        raise ValueError("Invalid DOI")
    return value


def initialise(root=ROOT):
    if root.exists() and not (root/"Metadata/catalog.duckdb").exists() and any(root.iterdir()):
        raise ValueError("Refusing to initialise a populated, unrecognised directory")
    for name in ("Documents/Public", "Documents/Institutional", "Inbox", "Metadata",
                 "Evidence", "Exports", "Backups"):
        (root/name).mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(root/"Metadata/catalog.duckdb")) as db:
        db.execute(SCHEMA + history.SCHEMA)
    for name, fields in (("intake", "report_id,work_id,doi,title,authors,year,version,url"),
                         ("permissions", "hostname,licence,authority,expires")):
        dest = root/"Metadata"/(name+".csv")
        if not dest.exists():
            dest.write_text(fields+"\n", encoding="utf-8")


@contextmanager
def connect(root=ROOT):
    path = root/"Metadata/catalog.duckdb"
    if not path.is_file():
        raise ValueError("Initialise the library first")
    with duckdb.connect(str(path)) as db:
        db.execute(history.SCHEMA)
        yield db


@contextmanager
def transaction(db):
    db.execute("BEGIN")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        db.execute("ROLLBACK")
        raise


def resolve(db, key):
    row = db.execute("SELECT report_id FROM aliases WHERE external_id=?", [key]).fetchone()
    if not row:
        raise ValueError("Unknown report ID")
    return row[0]


def location(db, key, provider, url, version, licence, direct):
    if not url or not url.startswith("https://"):
        return
    parts = urlsplit(url)
    if not parts.hostname or parts.username or parts.password or parts.fragment:
        return
    if re.search(r"(?i)(signature|token|credential|api[_-]?key|password)=", parts.query):
        return
    fields = [key, provider, url, version or "unknown", licence or "unknown", str(bool(direct))]
    ident = sha("\n".join(fields).encode())[:24]
    db.execute("INSERT OR IGNORE INTO locations VALUES (?,?,?,?,?,?,?,DEFAULT)", [ident, *fields])


def ingest(db, path):
    """Import a reports.csv or a minimal intake CSV atomically. Match exact DOIs only."""
    raw = path.read_bytes()
    digest = sha(raw)
    run = None
    if re.fullmatch(r"search-\d{4}-\d{2}-\d{2}-[a-f0-9]{32}", path.stem):
        receipt = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        if receipt.get("run_id") != path.stem or receipt.get("csv_hash") != digest:
            raise ValueError("Search receipt does not match the staged CSV")
        run = path.stem
    with io.StringIO(raw.decode("utf-8-sig"), newline="") as stream, transaction(db):
        reader = csv.DictReader(stream, strict=True)
        header = reader.fieldnames or []
        if not {"report_id", "doi"} <= set(header) or len(header) != len(set(header)):
            raise ValueError("Invalid intake header")
        count = 0
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Malformed row {reader.line_num}")
            key = row["report_id"].strip()
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", key):
                raise ValueError(f"Invalid report ID on row {reader.line_num}")
            if run:
                db.execute("INSERT OR IGNORE INTO retrievals VALUES (?,?,?)", [run, key, digest])
            value = doi(row["doi"])
            title = row.get("title", "").strip()
            citation = row.get("citation", "").strip()
            if not (value or title or citation):
                raise ValueError("A DOI or bibliographic description is required")
            prior = db.execute("""SELECT r.id,r.doi,r.citation,r.title FROM reports r
                                  JOIN aliases a ON a.report_id=r.id WHERE a.external_id=?""", [key]).fetchone()
            if prior:
                if prior[1] != value:
                    raise ValueError("Report ID reused for a different record")
            match = prior or db.execute("SELECT id FROM reports WHERE doi=?", [value]).fetchone()
            report = match[0] if match else key
            url = row.get("url", "").strip()
            if url in ("NA", "NR", "PENDING"):
                url = ""
            if url and (not url.startswith(("http://", "https://")) or not urlsplit(url).hostname
                        or "@" in urlsplit(url).netloc or urlsplit(url).fragment
                        or re.search(r"(?i)(signature|token|credential|api[_-]?key|password)=", url)):
                raise ValueError("Use a public bibliographic URL")
            pending = db.execute("""SELECT report_id FROM unresolved
                                    WHERE external_id=? AND provider='intake'""", [key]).fetchone()
            if pending and pending[0] != report:
                raise ValueError("Pending identifier reused for a different record")
            fields = {k: row[k].strip() for k in (*history.FIELDS, "data_family", "version_note") if k in row}
            if not history.observe(db, report, key, "intake", digest, reader.line_num, fields):
                continue
            if prior:
                continue
            if not match:
                db.execute("INSERT INTO reports VALUES (?,?,?,?,?,?,?,?,?)",
                           [key, row.get("work_id") or key, value, citation, title, row.get("authors", ""),
                            row.get("year", ""), row.get("version", ""), url])
            db.execute("INSERT INTO aliases VALUES (?,?,?)", [key, report, digest])
            db.execute("INSERT INTO events(report_id, action, detail) VALUES (?, 'intake', ?)", [report, key])
            count += 1
    return count
