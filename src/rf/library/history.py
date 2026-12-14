"""Private, append-only source observations and human decisions."""
import hashlib
import json
import unicodedata

SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (
    obs_id VARCHAR PRIMARY KEY, report_id VARCHAR, external_id VARCHAR, provider VARCHAR,
    source_hash VARCHAR, source_row INTEGER, original_fields JSON, prior_fields JSON,
    conflicts VARCHAR, observed TIMESTAMP DEFAULT current_timestamp);
CREATE TABLE IF NOT EXISTS decisions (
    obs_id VARCHAR PRIMARY KEY REFERENCES observations(obs_id), decision VARCHAR,
    reviewer VARCHAR, reason VARCHAR, decided TIMESTAMP DEFAULT current_timestamp);
CREATE TABLE IF NOT EXISTS relations (
    source_id VARCHAR, target_id VARCHAR, relation VARCHAR, reviewer VARCHAR, reason VARCHAR,
    recorded TIMESTAMP DEFAULT current_timestamp);
CREATE TABLE IF NOT EXISTS retrievals (
    run_id VARCHAR, external_id VARCHAR, source_hash VARCHAR, PRIMARY KEY(run_id,external_id));
CREATE VIEW IF NOT EXISTS current_relations AS
    SELECT * FROM (SELECT * FROM relations QUALIFY row_number() OVER
        (PARTITION BY source_id,target_id ORDER BY recorded DESC)=1)
    WHERE relation <> 'withdraw_link';
CREATE VIEW IF NOT EXISTS unresolved AS
    SELECT o.* FROM observations o ANTI JOIN decisions d USING(obs_id) WHERE o.conflicts <> '';
CREATE VIEW IF NOT EXISTS editions AS SELECT work_id,id,doi,title,version FROM reports;
CREATE VIEW IF NOT EXISTS holds AS
    SELECT report_id FROM unresolved
    UNION SELECT report_id FROM events WHERE action='title_conflict'
    UNION SELECT target_id FROM current_relations WHERE relation='retracts';
CREATE VIEW IF NOT EXISTS field_history AS
    SELECT o.obs_id,o.report_id,o.external_id,o.provider,o.source_hash,o.source_row,
        j.key AS field,json_extract_string(j.value,'$') AS observed_value,
        json_extract_string(o.prior_fields,j.key) AS previous_value,
        o.conflicts,d.decision,d.reviewer,d.reason,o.observed,d.decided
    FROM observations o LEFT JOIN decisions d USING(obs_id), json_each(o.original_fields) j;
"""
FIELDS = ("doi", "title", "authors", "year", "version", "citation", "work_id", "url")
RELATIONS = ("version_of", "corrects", "retracts", "shares_data", "replicates", "unrelated", "withdraw_link")


def known(value):
    return value and value.strip().upper() not in ("", "NA", "NR", "PENDING")


def norm(value):
    # Preserve signs, mathematical operators and digits in economic titles.
    text = unicodedata.normalize("NFC", value).casefold()
    return " ".join(text.split()).rstrip(". ")


def current(db, report):
    row = db.execute("""SELECT doi,title,authors,pubyear,version,citation,work_id,url
                        FROM reports WHERE id=?""", [report]).fetchone()
    return dict(zip(FIELDS, row)) if row else {}


def update(db, report, values):
    for field in ("title", "authors", "year", "version", "citation", "url"):
        if known(values.get(field)):
            column = "pubyear" if field == "year" else field
            db.execute(f"UPDATE reports SET {column}=? WHERE id=?", [values[field], report])


def observe(db, report, external, provider, digest, line, fields, *, flags=()):
    """Return whether identity can be used automatically. Caller owns the transaction."""
    oid = hashlib.sha256(json.dumps([provider, digest, external, line, report]).encode()).hexdigest()
    old = db.execute("""SELECT conflicts,decision FROM observations LEFT JOIN decisions USING(obs_id)
                        WHERE obs_id=?""", [oid]).fetchone()
    if old:
        return not old[0] or old[1] in ("retain", "replace")
    before = current(db, report)
    conflicts = list(flags)
    # Work IDs can be reviewer-local. Never change grouping on an incoming alias.
    for field in ("title", "version", "year", "authors", "citation"):
        a, b = before.get(field), fields.get(field)
        if known(a) and known(b) and norm(a) != norm(b):
            conflicts.append(field)
    if before and provider == "intake" and external == report and known(fields.get("work_id")):
        if fields["work_id"] != before["work_id"]:
            conflicts.append("work_id")
    db.execute("INSERT INTO observations VALUES (?,?,?,?,?,?,?,?,?,DEFAULT)",
               [oid, report, external, provider, digest, line, json.dumps(fields),
                json.dumps(before), "|".join(conflicts)])
    if conflicts:
        db.execute("INSERT INTO events VALUES (?, 'metadata_review', ?, DEFAULT)", [report, oid])
        return False
    if before:
        update(db, report, {k: v for k, v in fields.items() if not known(before.get(k))})
    return True


def decide(db, oid, decision, reviewer, reason):
    from .catalog import transaction
    if not reviewer.strip() or not reason.strip() or decision not in ("retain", "replace", "reject"):
        raise ValueError("Require a decision, reviewer and reason")
    with transaction(db):
        row = db.execute("""SELECT report_id,external_id,provider,source_hash,original_fields,conflicts,prior_fields
                            FROM unresolved WHERE obs_id=?""", [oid]).fetchone()
        if not row:
            raise ValueError("Unknown or already resolved observation")
        report, external, provider, digest, fields, conflicts, prior = row
        if decision == "replace":
            if "work_id" in conflicts:
                raise ValueError("Record a separate edition relationship instead")
            values = json.loads(fields)
            before = json.loads(prior)
            now = current(db, report)
            changes = {k: v for k, v in values.items() if k in conflicts.split("|") or not known(now.get(k))}
            if any(now.get(k) != before.get(k) for k in changes):
                raise ValueError("Catalogue changed. Recheck against the current edition")
            update(db, report, changes)
            db.execute("UPDATE documents SET state='check_edition' WHERE report_id=?", [report])
            db.execute("INSERT INTO events VALUES (?, 'reassess_evidence', ?, DEFAULT)", [report, oid])
        if provider == "intake" and decision != "reject":
            prior = db.execute("SELECT report_id FROM aliases WHERE external_id=?", [external]).fetchone()
            if prior and prior[0] != report:
                raise ValueError("Identifier already linked to another report")
            if not prior:
                db.execute("INSERT INTO aliases VALUES (?,?,?)", [external, report, digest])
        db.execute("INSERT INTO decisions VALUES (?,?,?,?,DEFAULT)", [oid, decision, reviewer, reason])
        db.execute("INSERT INTO events VALUES (?, 'metadata_decision', ?, DEFAULT)", [report, oid])


def relate(db, source, target, relation, reviewer, reason):
    from .catalog import resolve, transaction
    if relation not in RELATIONS or not reason.strip() or not reviewer.strip():
        raise ValueError("Require a relationship, reviewer and reason")
    with transaction(db):
        source, target = resolve(db, source), resolve(db, target)
        if source == target:
            raise ValueError("An edition cannot be related to itself")
        active = db.execute("""SELECT relation FROM current_relations
                               WHERE source_id=? AND target_id=?""", [source, target]).fetchone()
        if active and relation != "withdraw_link":
            raise ValueError("Withdraw the current link explicitly before changing it")
        if not active and relation == "withdraw_link":
            raise ValueError("No current link to withdraw")
        db.execute("INSERT INTO relations VALUES (?,?,?,?,?,DEFAULT)",
                   [source, target, relation, reviewer, reason])
        db.execute("INSERT INTO events VALUES (?, 'reassess_evidence', ?, DEFAULT)",
                   [target, relation + " " + source])
