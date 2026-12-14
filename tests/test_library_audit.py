"""Offline regressions for the CoLRev audit. No local desktop or remote sources."""
import json

import pytest

from rf.library import catalog, documents, exports, history, providers, reconcile


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(providers.time, "sleep", lambda _: None)
    catalog.initialise(tmp_path)
    with catalog.connect(tmp_path) as conn:
        yield conn


def load(root, db, body):
    path = root/"input.csv"
    path.write_text("report_id,doi,title,version,year\n"+body, encoding="utf-8")
    return catalog.ingest(db, path)


def test_conflicting_doi_quarantined(db, tmp_path):
    assert load(tmp_path, db, "A,10.1234/x,Study +1,draft,2025\n") == 1
    for _ in range(2):
        assert load(tmp_path, db, "B,10.1234/x,Study -1,article,2026\n") == 0
    with pytest.raises(ValueError):
        catalog.resolve(db, "B")
    [(oid, fields)] = db.execute("select obs_id, conflicts from unresolved").fetchall()
    assert set(fields.split("|")) == {"title", "version", "year"}
    exports.report(db, tmp_path)
    assert "Check metadata" in (tmp_path/"Library.html").read_text()
    assert not (tmp_path/"Exports/zotero.ris").read_text()
    assert db.execute("""select previous_value,observed_value from field_history
        where field='title' and external_id='B'""").fetchone() == ("Study +1", "Study -1")
    history.decide(db, oid, "reject", "C", "mismatched publication")
    assert load(tmp_path, db, "B,10.1234/x,Study -1,article,2026\n") == 0
    with pytest.raises(ValueError):
        catalog.resolve(db, "B")
    assert not db.execute("select * from unresolved").fetchall()
    with pytest.raises(ValueError):
        history.decide(db, oid, "retain", "C", "second guess")


def test_reused_id_and_provider_changes(db, tmp_path):
    load(tmp_path, db, "A,10.1234/x,First title,,\n")
    assert load(tmp_path, db, "B,10.1234/x,FIRST  TITLE.,,\n") == 1
    load(tmp_path, db, "A,10.1234/x,Corrected title,,\n")
    oid = db.execute("select obs_id from unresolved").fetchone()[0]
    history.decide(db, oid, "replace", "C", "checked original")
    assert history.current(db, "A")["title"] == "Corrected title"
    providers.apply_metadata(db, "A", "openalex", "10.1234/x",
                             {"doi":"10.1234/x", "title":"Third", "is_retracted":True})
    assert "retraction" in db.execute("select conflicts from unresolved").fetchone()[0]
    assert history.current(db, "A")["title"] == "Corrected title"
    assert db.execute("select count(*) from decisions").fetchone() == (1,)


def test_held_record_excluded_from_auto_download(db, tmp_path, monkeypatch):
    load(tmp_path, db, "A,10.1234/x,First,,\nB,10.1234/x,Second,,\n")
    catalog.location(db, "A", "test", "https://example.org/a.pdf", "draft", "cc-by", True)
    (tmp_path/"Metadata/permissions.csv").write_text(
        "hostname,licence,authority,expires\nexample.org,cc-by,https://example.org/p,2099-01-01\n")
    monkeypatch.setattr(documents, "public_host", lambda *_: pytest.fail("No network allowed"))
    documents.fetch(db, tmp_path, 1)
    oid = db.execute("select obs_id from unresolved").fetchone()[0]
    history.decide(db, oid, "retain", "C", "alias verified")
    assert catalog.resolve(db, "B") == "A"


def test_edition_history(db, tmp_path):
    load(tmp_path, db, "A,,Draft,draft,2020\nB,,Article,journal,2021\n")
    for relation in ["version_of", "withdraw_link"]:
        history.relate(db, "A", "B", relation, "C", "fixture")
    assert db.execute("select count(*) from relations").fetchone() == (2,)
    with pytest.raises(ValueError):
        history.relate(db, "A", "A", "version_of", "C", "self")
    assert db.execute("select count(*) from reports").fetchone() == (2,)


def test_unique_receipts_and_pages(db, tmp_path, monkeypatch):
    def respond(url, params, limit):
        ids = {1: [1, 2], 2: [2, 3]}[params["page"]]
        return "ok", json.dumps({"meta":{"count":4}, "results":[
            {"id":f"W{i}", "title":f"Fiction {i}"} for i in ids]}).encode()
    monkeypatch.setattr(providers, "get", respond)
    names = [providers.discover(tmp_path, "fiction", 2, pages=2) for _ in range(2)]
    assert names[0] != names[1]
    receipts = [json.loads((tmp_path/"Metadata"/(n+".json")).read_text()) for n in names]
    assert receipts[0]["csv_hash"] == receipts[1]["csv_hash"]
    assert receipts[0]["captured"] == 3 and receipts[0]["status"] == "check_pagination"
    for name in names:
        catalog.ingest(db, tmp_path/"Metadata"/(name+".csv"))
    assert db.execute("select count(*) from retrievals").fetchone() == (6,)
    assert db.execute("select count(*) from reports").fetchone() == (3,)
    staged = tmp_path/"Metadata"/(names[0]+".csv")
    staged.write_text("changed")
    with pytest.raises(ValueError, match="receipt"):
        catalog.ingest(db, staged)
    monkeypatch.setattr(providers, "get", lambda *_: ("http_429", b""))
    with pytest.raises(ValueError):
        providers.discover(tmp_path, "fiction", 1)
    receipts = list((tmp_path/"Metadata").glob("search-*.json"))
    assert len(receipts) == 3
    assert sum(json.loads(p.read_text())["status"] == "incomplete" for p in receipts) == 1
    assert len(list((tmp_path/"Metadata").glob("search-*.csv"))) == 2


def test_reconciliation(tmp_path):
    manifest, a, b = [tmp_path/f"{n}.csv" for n in ("manifest", "A", "B")]
    manifest.write_text("report_id\n"+"".join(f"M{i}\n" for i in range(10)))
    header = "reviewer,report_id,stage,decision,reason,date\n"
    a.write_text(header+"A,M0,full_text,include,,2026-12-13\n")
    b.write_text(header+"B,M0,full_text,exclude,scope,2026-12-13\n")
    result = reconcile.compare(manifest, a, b, "v1", "full_text")
    assert (result["eligible"], result["agreement"], result["complete"]) == (1, 0, False)
    assert len(result["missing"][0]) == 9
    assert reconcile.compare(manifest, a, b, "v1", "title_abstract")["agreement"] is None
    with pytest.raises(ValueError):
        reconcile.compare(manifest, a, a, "v1", "full_text")
    b.write_text(header+"B,M0,full_text,uncertain,,2026-12-13\n"*2)
    with pytest.raises(ValueError):
        reconcile.compare(manifest, a, b, "v1", "full_text")


def test_retraction_and_impact(db, tmp_path):
    load(tmp_path, db, "A,,First,,\nB,,Correction,,\nC,,Other,,\n")
    history.relate(db, "B", "A", "retracts", "C", "synthetic notice")
    with pytest.raises(ValueError, match="Withdraw"):
        history.relate(db, "B", "A", "shares_data", "C", "must not clear a retraction")
    exports.report(db, tmp_path)
    assert "TI  - First" not in (tmp_path/"Exports/zotero.ris").read_text()
    claims, links = tmp_path/"claims.csv", tmp_path/"links.csv"
    claims.write_text("claim_id,report_id,verification,locator\n"
                      "C1,A,primary_checked,p.1\nC2,C,abstract_only,abstract\n")
    links.write_text("from_claim,to_claim,relation\nC1,C2,qualifies\nC2,C1,supports\n")
    result = reconcile.impact(db, claims, links)
    assert result["connected"] == ["C2"]
    assert "metadata hold" in result["direct"]["C1"]
    history.relate(db, "B", "A", "withdraw_link", "C", "error")
    assert db.execute("select count(*) from holds").fetchone() == (0,)
    links.write_text("from_claim,to_claim,relation\nC1,C3,supports\n")
    with pytest.raises(ValueError, match="Dangling"):
        reconcile.impact(db, claims, links)


def test_migration_and_atomic_failure(tmp_path):
    import duckdb
    (tmp_path/"Metadata").mkdir()
    (tmp_path/"Exports").mkdir()
    with duckdb.connect(str(tmp_path/"Metadata/catalog.duckdb")) as old:
        old.execute(catalog.SCHEMA)
        old.execute("INSERT INTO reports VALUES ('A','A',NULL,'','Old','','','','')")
        old.execute("INSERT INTO aliases VALUES ('A','A','old')")
    with catalog.connect(tmp_path) as db:
        with pytest.raises(ValueError):
            load(tmp_path, db, "A,,New,,\nB,bad,Invalid,,\n")
        assert db.execute("SELECT count(*) FROM observations").fetchone() == (0,)
        assert history.current(db, "A")["title"] == "Old"
        assert exports.report(db, tmp_path) == 1
