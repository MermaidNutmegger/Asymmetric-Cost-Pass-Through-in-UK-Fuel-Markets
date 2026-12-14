"""Compare independent returns only after both reviewers have submitted."""
from collections import Counter
import csv
from datetime import date
from io import StringIO
import json
import re
from uuid import uuid4

from .catalog import sha


def read_csv(path, required):
    raw = path.read_bytes()
    reader = csv.DictReader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    columns = reader.fieldnames or []
    if not set(required) <= set(columns) or len(columns) != len(set(columns)):
        raise ValueError("Invalid review headers")
    rows = list(reader)
    if any(None in row or None in row.values() for row in rows):
        raise ValueError("Malformed review row")
    return sha(raw), rows


def compare(manifest, left, right, criteria, stage):
    digest, rows = read_csv(manifest, ["report_id"])
    ids = [r["report_id"] for r in rows]
    if not ids or len(set(ids)) != len(ids) or not all(re.fullmatch(r"[A-Za-z0-9_-]+", k) for k in ids):
        raise ValueError("Require a non-empty manifest with unique report IDs")
    if stage not in ("title_abstract", "full_text") or not criteria.strip():
        raise ValueError("Require stage and criteria version")
    expected = set(ids)
    inputs = {}
    returns = []
    for path in (left, right):
        source, rows = read_csv(path, "reviewer report_id stage decision reason date".split())
        reviewers = {r["reviewer"].strip().casefold() for r in rows}
        if len(reviewers) != 1 or not next(iter(reviewers)) or next(iter(reviewers)) in inputs:
            raise ValueError("Require two distinct single-reviewer ledgers")
        inputs[next(iter(reviewers))] = source
        selected = {}
        for row in rows:
            if row["stage"] not in ("title_abstract", "full_text", "adjudication"):
                raise ValueError("Unknown screening stage")
            if row["stage"] != stage:
                continue
            key, decision = row["report_id"], row["decision"]
            if key not in expected or key in selected:
                raise ValueError("Unexpected or duplicate decision ID")
            if decision not in ("include", "exclude", "uncertain", "inaccessible"):
                raise ValueError("Unknown decision")
            if decision == "exclude" and not row["reason"].strip():
                raise ValueError("Exclusion missing reason")
            date.fromisoformat(row["date"])
            selected[key] = row
        returns.append(selected)
    matrix = Counter()
    issues = {}
    agree = eligible = 0
    for key in ids:
        a, b = (group.get(key, {}) for group in returns)
        x, y = a.get("decision", "missing"), b.get("decision", "missing")
        matrix[x + "/" + y] += 1
        if {x, y} <= {"include", "exclude"}:
            eligible += 1
            agree += int(x == y)
            if x != y:
                issues[key] = "disagreement"
            elif x == "exclude" and a["reason"].strip() != b["reason"].strip():
                issues[key] = "check exclusion reasons"
        else:
            issues[key] = x + "/" + y
    return dict(manifest_hash=digest, criteria=criteria, stage=stage, reviewer_hashes=inputs,
                reviewer_order=list(inputs), candidates=len(ids), matrix=dict(matrix),
                missing=[sorted(expected - set(r)) for r in returns], issues=issues,
                agreed=agree, eligible=eligible, agreement=agree/eligible if eligible else None,
                complete=eligible == len(ids), needs_review=bool(issues))


def impact(db, claims, links):
    """Flag claims and connected arguments for review, without changing any verdict."""
    ch, rows = read_csv(claims, ["claim_id", "report_id", "verification", "locator"])
    lh, edges = read_csv(links, ["from_claim", "to_claim", "relation"])
    aliases = dict(db.execute("SELECT external_id,report_id FROM aliases").fetchall())
    held = {r[0] for r in db.execute("SELECT report_id FROM holds").fetchall()}
    changed = {r[0] for r in db.execute(
        "SELECT DISTINCT report_id FROM events WHERE action='reassess_evidence'").fetchall()}
    confirmed = {r[0] for r in db.execute(
        "SELECT DISTINCT report_id FROM documents WHERE state='confirmed'").fetchall()}
    graph, states, direct = {}, {}, {}
    for row in rows:
        cid, source = row["claim_id"], row["report_id"]
        if not cid.strip() or cid in graph:
            raise ValueError("Missing or duplicate claim ID")
        graph[cid] = set()
        report = aliases.get(source)
        state = row["verification"]
        if state not in ("primary_checked", "partial_checked", "abstract_only", "secondary_only", "unresolved"):
            raise ValueError("Unknown verification state")
        states[cid] = state
        reasons = []
        if not report:
            reasons.append("unknown edition")
        if report in held:
            reasons.append("metadata hold")
        if report in changed:
            reasons.append("reassessment history")
        if state == "primary_checked" and report not in confirmed:
            reasons.append("no locally confirmed copy")
        if state == "primary_checked" and row["locator"].strip().upper() in ("", "NA", "NR", "PENDING"):
            reasons.append("missing locator")
        if reasons:
            direct[cid] = reasons
    for row in edges:
        a, b = row["from_claim"], row["to_claim"]
        if a not in graph or b not in graph:
            raise ValueError("Dangling claim link")
        graph[a].add(b)
        graph[b].add(a)
    seen, stack = set(direct), list(direct)
    while stack:
        for neighbour in graph[stack.pop()] - seen:
            seen.add(neighbour)
            stack.append(neighbour)
    return dict(claims_hash=ch, links_hash=lh, states=dict(Counter(states.values())),
                direct=direct, connected=sorted(seen - set(direct)))


def save(root, result, prefix="reconciliation"):
    target = root/"Evidence"/(prefix+"-"+uuid4().hex+".json")
    with target.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    return target
