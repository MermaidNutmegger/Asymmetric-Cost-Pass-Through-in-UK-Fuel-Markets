"""Local processing of explicitly permitted documents. No AI or external OCR calls."""
import os
import re
import shutil
import tempfile
import time
from io import BytesIO
from pathlib import Path

import requests
from pypdf import PdfReader

from .catalog import resolve, sha, transaction
from .providers import MAX_PDF, get, permitted, policies, public_host


def inspect_pdf(data):
    if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-2048:]:
        raise ValueError("Not a complete PDF container")
    try:
        doc = PdfReader(BytesIO(data), strict=True)
        if doc.is_encrypted or not 1 <= len(doc.pages) <= 1000:
            raise ValueError("Unsupported document")
        pages = [p.extract_text() or "" for p in doc.pages]
    except Exception as exc:
        raise ValueError("Could not safely extract this PDF") from exc
    return pages


def store(db, root, key, data, source, category, edition, basis):
    if not basis.strip() or not edition.strip() or category not in ("Public", "Institutional"):
        raise ValueError("Specify the access basis, category and edition")
    if len(data) > MAX_PDF or shutil.disk_usage(root).free < 2*1024**3:
        raise ValueError("File too large or low free space")
    key = resolve(db, key)
    digest = sha(data)
    previous = db.execute("SELECT report_id,category FROM documents WHERE digest=?", [digest]).fetchone()
    if previous:
        if previous != (key, category):
            raise ValueError("Identical document already assigned elsewhere")
        if sha((root/"Documents"/category/(digest+".pdf")).read_bytes()) != digest:
            raise ValueError("Stored PDF mismatch")
        return digest
    pages = inspect_pdf(data)
    sparse = sum(len(text.strip()) < 80 for text in pages)
    identifier, title = db.execute("SELECT doi,title FROM reports WHERE id=?", [key]).fetchone()
    front = "\n".join(pages[:2]).casefold()
    normal = lambda x: " ".join(re.findall(r"\w+", x.casefold()))
    tokens = {v.rstrip(".,;)") for v in re.findall(r"10\.\d{4,9}/[^\s]+", front)}
    match = (identifier and identifier in tokens) or (len(normal(title)) >= 20 and normal(title) in normal(front))
    state = "scan_review" if sparse > len(pages)/2 else "check_edition" if match else "identity_review"
    dest = root/"Documents"/category/(digest+".pdf")
    if dest.exists() and sha(dest.read_bytes()) != digest:
        raise ValueError("Existing PDF mismatch")
    if not dest.exists():
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as f:
            f.write(data)
            temp = Path(f.name)
        try:
            os.replace(temp, dest)
        finally:
            temp.unlink(missing_ok=True)
    with transaction(db):
        db.execute("INSERT INTO documents VALUES (?,?,?,?,?,?,?,?,?,DEFAULT)",
                   [digest, key, source, category, edition, len(pages), sparse, state, basis])
        db.executemany("INSERT INTO pages VALUES (?,?,?)", [(digest, i, s) for i, s in enumerate(pages, 1)])
        db.execute("INSERT INTO events(report_id, action, detail) VALUES (?, 'stored', ?)", [key, digest])
    return digest


def confirm(db, root, digest, note):
    row = db.execute("SELECT report_id,category FROM documents WHERE digest=?", [digest]).fetchone()
    if not row or not note.strip():
        raise ValueError("Require an existing digest and a manual edition check")
    key, category = row
    if db.execute("SELECT 1 FROM holds WHERE report_id=?", [key]).fetchone():
        raise ValueError("Resolve metadata before confirming this edition")
    if sha((root/"Documents"/category/(digest+".pdf")).read_bytes()) != digest:
        raise ValueError("File no longer matches")
    with transaction(db):
        db.execute("UPDATE documents SET state='confirmed' WHERE digest=?", [digest])
        db.execute("INSERT INTO events(report_id, action, detail) VALUES (?, 'manual_check', ?)", [key, digest+" "+note])


def fetch(db, root, limit, retry_interrupted=False):
    rules = policies(root/"Metadata/permissions.csv")
    if not rules:
        raise ValueError("No current host and licence permissions")
    rows = db.execute("""SELECT id,report_id,url,version,licence FROM locations l
        WHERE direct AND NOT EXISTS (SELECT 1 FROM documents d WHERE d.report_id=l.report_id)
        AND NOT EXISTS (SELECT 1 FROM holds u WHERE u.report_id=l.report_id)
        AND NOT EXISTS (SELECT 1 FROM events e WHERE e.report_id=l.report_id
            AND (e.action='title_conflict' OR (e.action='fetch' AND starts_with(e.detail,l.id)
                AND NOT (? AND ends_with(e.detail, ' network_or_storage_error')))))
        ORDER BY CASE lower(version) WHEN 'publishedversion' THEN 0 WHEN 'acceptedversion' THEN 1 ELSE 2 END,
        report_id,id""", [retry_interrupted]).fetchall()
    done = set()
    for loc, key, url, edition, licence in rows:
        if limit <= 0:
            break
        basis = permitted(url, licence, rules)
        if key in done or not basis:
            continue
        limit -= 1
        try:
            if not public_host(url):
                raise ValueError("Non-public location")
            status, data = get(url, {}, MAX_PDF)
            if status == "ok":
                store(db, root, key, data, loc, "Public", edition, licence+" "+basis)
                done.add(key)
        except (requests.RequestException, OSError):
            status = "network_or_storage_error"
        except ValueError:
            status = "manual_review"
        db.execute("INSERT INTO events(report_id, action, detail) VALUES (?, 'fetch', ?)", [key, loc+" "+status])
        if status in {"http_401", "http_403", "http_429", "network_or_storage_error"} or status.startswith("http_5"):
            break
        time.sleep(2)


def verify(db, root):
    files = set()
    for digest, category, n in db.execute("SELECT digest,category,pages FROM documents").fetchall():
        path = root/"Documents"/category/(digest+".pdf")
        count = db.execute("SELECT count(*) FROM pages WHERE digest=?", [digest]).fetchone()[0]
        if not path.is_file() or sha(path.read_bytes()) != digest or count != n:
            raise ValueError("Document or page count mismatch")
        files.add(path)
    if set((root/"Documents").glob("*/*.pdf")) != files:
        raise ValueError("Uncatalogued PDF in managed storage")
    return len(files)
