"""Offline fixtures only. No provider, university session or real paper."""
import json
from io import BytesIO

import pytest
import requests
from matplotlib.figure import Figure

from rf.library import catalog, documents, exports, providers


@pytest.fixture
def db(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail("No network access in library tests")
    monkeypatch.setattr(requests.Session, "get", fail)
    monkeypatch.setattr(providers.time, "sleep", lambda _: None)
    catalog.initialise(tmp_path)
    with catalog.connect(tmp_path) as conn:
        yield conn


def intake(db, root, extra=""):
    path = root/"list.csv"
    path.write_text("report_id,doi,title\nA1,https://doi.org/10.1234/SYNTH,\n"+extra)
    return catalog.ingest(db, path)


def pdf():
    fig = Figure(figsize=(6, 2))
    fig.text(.05, .8, "A fictional paper for a software check")
    fig.text(.05, .6, "10.1234/synth")
    fig.text(.05, .4, "Synthetic document without any academic results")
    out = BytesIO()
    fig.savefig(out, format="pdf")
    return out.getvalue()


def test_empty_and_repeat(db, tmp_path):
    assert exports.report(db, tmp_path) == 0
    assert documents.verify(db, tmp_path) == 0
    assert not providers.policies(tmp_path/"Metadata/permissions.csv")
    with pytest.raises(ValueError, match="No current"):
        documents.fetch(db, tmp_path, 1)
    with pytest.raises(ValueError):
        catalog.initialise(tmp_path/"Exports")


def test_doi_and_aliases(db, tmp_path):
    assert intake(db, tmp_path, "B1,doi:10.1234/synth,\n") == 2
    assert catalog.resolve(db, "B1") == "A1"
    assert intake(db, tmp_path) == 0
    assert exports.report(db, tmp_path) == 1
    with pytest.raises(ValueError, match="different"):
        intake(db, tmp_path, "D1,10.1234/a,\nA1,10.1234/b,\n")
    assert db.execute("select count(*) from reports").fetchone()[0] == 1


def test_contract_import(db, tmp_path):
    path = tmp_path/"reports.csv"
    path.write_text("report_id,work_id,citation,version,doi,url\n"
                    "R1,W1,Fictional draft,preprint,NR,https://example.org/preprint\n"
                    "R2,W1,Fictional article,journal,10.1234/test,NR\n")
    catalog.ingest(db, path)
    assert db.execute("select count(*),count(distinct work_id) from reports").fetchone() == (2, 1)


def test_enrich_and_export(db, tmp_path, monkeypatch):
    intake(db, tmp_path)
    msg = {"message": {"DOI":"10.1234/synth", "title":["=Fake <script>"],
                       "author":[{"family":"Tester", "given":"A"}], "issued":{"date-parts":[[2020]]},
                       "reference":[{"DOI":"10.1234/fiction"}]}}
    monkeypatch.setattr(providers, "get", lambda *a: ("ok", json.dumps(msg).encode()))
    providers.lookup(db, "crossref", 1)
    providers.lookup(db, "crossref", 1)
    assert db.execute("select count(*) from lookups").fetchone()[0] == 1
    assert db.execute("select identifier from citations").fetchone()[0] == "10.1234/fiction"
    exports.report(db, tmp_path)
    assert "&lt;script&gt;" in (tmp_path/"Library.html").read_text()
    assert "'=Fake" in (tmp_path/"Exports/queue.csv").read_text(encoding="utf-8-sig")
    assert "DO  - 10.1234/synth" in (tmp_path/"Exports/zotero.ris").read_text()


def test_openalex_and_unpaywall(db, tmp_path, monkeypatch):
    intake(db, tmp_path)
    monkeypatch.delenv("UNPAYWALL_EMAIL", raising=False)
    with pytest.raises(ValueError):
        providers.lookup(db, "unpaywall", 1)
    monkeypatch.setenv("UNPAYWALL_EMAIL", "synthetic@example.org")
    for name, payload in [
            ("openalex", {"locations":[{"is_oa":False, "pdf_url":"https://example.org/pay.pdf"},
                                       {"is_oa":True, "pdf_url":"https://example.org/a.pdf",
                                        "landing_page_url":"https://example.org/a"}]}),
            ("unpaywall", {"oa_locations":[{"url_for_pdf":"https://example.org/b.pdf"}]})]:
        payload["doi"] = "10.1234/synth"
        monkeypatch.setattr(providers, "get", lambda *a: ("ok", json.dumps(payload).encode()))
        providers.lookup(db, name, 1)
    assert db.execute("select count(*) from locations where direct").fetchone()[0] == 2
    assert db.execute("select count(*) from locations where not direct").fetchone()[0] == 1


def test_wrong_doi_and_throttle(db, tmp_path, monkeypatch):
    intake(db, tmp_path, "B1,10.1234/other,\n")
    monkeypatch.setattr(providers, "get", lambda *a: ("http_429", b""))
    providers.lookup(db, "crossref", 2)
    assert db.execute("select count(*) from lookups").fetchone() == (1,)
    monkeypatch.setattr(providers, "get", lambda *a: ("ok", b'{"doi":"10.1234/wrong"}'))
    providers.lookup(db, "openalex", 1)
    assert db.execute("select status from lookups where provider='openalex'").fetchone() == ("invalid_response",)


def test_files_and_confirmation(db, tmp_path):
    intake(db, tmp_path)
    data = pdf()
    args = ("manual", "Institutional", "fixture", "synthetic")
    digest = documents.store(db, tmp_path, "A1", data, *args)
    assert documents.store(db, tmp_path, "A1", data, *args) == digest
    assert db.execute("select state from documents").fetchone() == ("check_edition",)
    documents.confirm(db, tmp_path, digest, "fixture only")
    assert documents.verify(db, tmp_path) == 1
    exports.report(db, tmp_path)
    assert "Synthetic document" not in (tmp_path/"Library.html").read_text()
    assert "Confirmed" in (tmp_path/"Library.html").read_text()
    (tmp_path/"Documents/Institutional"/(digest+".pdf")).write_bytes(b"changed")
    with pytest.raises(ValueError, match="mismatch"):
        documents.verify(db, tmp_path)


@pytest.mark.parametrize("data", [b"<html>login</html>", b"%PDF-1.4\npartial", b"%PDF-1.4\n%%EOF"])
def test_reject_non_document(db, tmp_path, data):
    intake(db, tmp_path)
    with pytest.raises(ValueError):
        documents.store(db, tmp_path, "A1", data, "test", "Public", "fiction", "fixture")
    assert documents.verify(db, tmp_path) == 0


def test_fetch_permissions_and_resume(db, tmp_path, monkeypatch):
    intake(db, tmp_path)
    path = tmp_path/"Metadata/permissions.csv"
    with path.open("a") as f:
        f.write("example.org,cc-by,https://example.org/permission,2099-01-01\n")
    for url in ["http://example.org", "https://example.org.evil.com/a", "https://example.org:300/a",
                "https://user@example.org/a"]:
        assert not providers.permitted(url, "cc-by", providers.policies(path))
    catalog.location(db, "A1", "test", "https://example.org/a.pdf", "publishedVersion", "cc-by", True)
    monkeypatch.setattr(documents, "public_host", lambda _: True)
    def interrupted(*args):
        raise requests.ConnectionError()
    monkeypatch.setattr(documents, "get", interrupted)
    documents.fetch(db, tmp_path, 2)
    assert documents.verify(db, tmp_path) == 0
    monkeypatch.setattr(documents, "get", lambda *a: ("ok", pdf()))
    documents.fetch(db, tmp_path, 1)
    assert documents.verify(db, tmp_path) == 0
    documents.fetch(db, tmp_path, 1, retry_interrupted=True)
    assert documents.verify(db, tmp_path) == 1
    documents.fetch(db, tmp_path, 1)
    assert db.execute("select count(*) from events where action='fetch'").fetchone() == (2,)


def test_discovery_stages_only(db, tmp_path, monkeypatch):
    payload = {"meta": {"count": 50}, "results": [{"id": "https://openalex.org/W1234",
               "title": "First fictional title for tests", "doi": "10.1234/a"}]}
    monkeypatch.setattr(providers, "get", lambda *a: ("ok", json.dumps(payload).encode()))
    name = providers.discover(tmp_path, "fiction", 1)
    assert db.execute("select count(*) from reports").fetchone() == (0,)
    path = tmp_path/"Metadata"/name
    assert json.loads(path.with_suffix(".json").read_text())["captured"] == 1
    assert catalog.ingest(db, path.with_suffix(".csv")) == 1
    intake(db, tmp_path, "R2,,First fictional title for tests\n")
    assert exports.report(db, tmp_path) == 3
    assert "First fictional" in (tmp_path/"Exports/possible_versions.csv").read_text(encoding="utf-8-sig")


def test_local_zotero_client(db, tmp_path):
    from rf.library import zotero
    try:
        http, _ = zotero.dependencies()
    except ValueError:
        pytest.skip("Optional PyZotero client unavailable")
    calls = []
    def respond(req):
        calls.append(req.url)
        assert req.method == "GET" and req.url.host == "127.0.0.1"
        assert req.url.path == "/api/users/0/collections/TEST1234/items/top"
        assert "authorization" not in req.headers
        start = int(req.url.params["start"])
        records = [{"key": f"F{i:07d}", "data": {"itemType": "journalArticle", "collections": ["TEST1234"],
                    "title": f"Fictional example {i}", "abstractNote": "NEVER_COPY",
                    "date": "2025", "creators": [{"creatorType":"author","name":"Fiction"}]}}
                   for i in range(start, min(start+100, 101))]
        return http.Response(200, json=records)
    path = zotero.snapshot(tmp_path, "TEST1234", transport=http.MockTransport(respond))
    assert len(calls) == 2 and "NEVER_COPY" not in path.read_text()
    assert catalog.ingest(db, path) == 101
    with pytest.raises(ValueError):
        zotero.snapshot(tmp_path, "../other")


def test_zotero_project_link_and_duplicate_editions(db, tmp_path):
    from rf.library import zotero
    try:
        http, _ = zotero.dependencies()
    except ValueError:
        pytest.skip("Optional PyZotero client unavailable")
    path = "/api/users/0/collections/TEST1234"
    data = {"name": "UK Fuel Market Economics", "parentCollection": False}
    calls = []

    def respond(req):
        calls.append(req.url.path)
        assert req.method == "GET" and req.url.host == "127.0.0.1"
        if req.url.path == path:
            return http.Response(200, json={"key": "TEST1234", "data": data, "meta": {"numItems": 2}})
        assert req.url.path == path + "/items/top"
        return http.Response(200, json=[
            {"key": f"FAKE000{i}", "data": {"itemType": "journalArticle", "collections": ["TEST1234"],
              "title": "Fictional example", "DOI": doi}}
            for i, doi in enumerate(["10.1234/Example", "https://doi.org/10.1234/example"])])

    transport = http.MockTransport(respond)
    assert zotero.check_project(tmp_path, "test1234", transport=transport) == ("TEST1234", 2)
    assert zotero.check_project(tmp_path, transport=transport) == ("TEST1234", 2)
    assert calls == [path, path]
    staged = zotero.snapshot(tmp_path, transport=transport)
    assert staged == zotero.snapshot(tmp_path, transport=transport)
    assert catalog.ingest(db, staged) == 2
    assert catalog.ingest(db, staged) == 0
    assert db.execute("SELECT count(*) FROM reports").fetchone() == (1,)
    assert catalog.resolve(db, "Z_FAKE0000") == catalog.resolve(db, "Z_FAKE0001")
    for name, parent in [("Unrelated", False), (zotero.PROJECT, "PARENT01")]:
        data.update(name=name, parentCollection=parent)
        with pytest.raises(ValueError, match="top-level"):
            zotero.snapshot(tmp_path, transport=transport)
        assert calls[-1] == path
