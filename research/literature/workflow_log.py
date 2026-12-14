"""Offline record keeping for human evaluation. No source retrieval or model calls."""
import argparse
import csv
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

HOME = Path(__file__).resolve().parents[2] / "data/processed/literature-workflow"
FIELDS = {
    "sessions": "session_id,date,role,stage,model,reasoning,brief_version,prior_exposure,"
                "inputs,outputs,active_minutes,cost_gbp,notes",
    "checks": "session_id,report_id,unit_id,dimension,sample,reviewer,locator,verdict,corrected,issue_id",
    "pairs": "report_id,stage,decision_a,decision_b",
    "changes": "date,issue_id,target,original,problem,evidence,action,owner,recheck,status,lesson",
}
DIMENSIONS = ("bibliography", "support", "number", "qualification")
SAMPLES = ("critical", "sampled")
DECISIONS = {"include", "exclude", "uncertain", "inaccessible"}


def initialise(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, header in FIELDS.items():
        path = folder / (name + ".csv")
        if not path.exists():
            with path.open("x", encoding="utf-8", newline="") as stream:
                csv.writer(stream).writerow(header.split(","))
    journal = folder / "NOTES.md"
    if not journal.exists():
        with journal.open("x", encoding="utf-8") as stream:
            stream.write(Path(__file__).with_name("NOTE_TEMPLATE.md").read_text(encoding="utf-8"))


def read(folder, name):
    with (folder / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != FIELDS[name].split(","):
            raise ValueError(f"Unexpected columns in {name}")
        for row in reader:
            if None in row or any(v is None or not v.strip() for v in row.values()):
                raise ValueError(f"Missing or extra field in {name} row {reader.line_num}")
            yield {k: v.strip() for k, v in row.items()}


def unique(seen, key):
    if key in seen:
        raise ValueError("Duplicate record in snapshot")
    seen.add(key)


def amount(value):
    if value == "NR":
        return None
    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("Expected a nonnegative number or NR") from exc
    if not number.is_finite() or number < 0:
        raise ValueError("Invalid resource measurement")
    return number


def rate(num, denom):
    return f"{num}/{denom} ({num/denom:.1%})" if denom else "unmeasured"


def summary(folder):
    sessions, checks, pairs, issues, reports = set(), set(), set(), set(), set()
    resources = {"active_minutes": [], "cost_gbp": []}
    for r in read(folder, "sessions"):
        unique(sessions, r["session_id"])
        for key, values in resources.items():
            values.append(amount(r[key]))
    states = Counter()
    for r in read(folder, "changes"):
        if r["issue_id"] == "NA" or r["status"] not in {"open", "resolved", "escalated"}:
            raise ValueError("Invalid issue")
        unique(issues, r["issue_id"])
        states[r["status"]] += 1
    scores = Counter()
    for r in read(folder, "checks"):
        dim, sample, verdict = r["dimension"], r["sample"], r["verdict"]
        if r["session_id"] not in sessions or dim not in DIMENSIONS or sample not in SAMPLES:
            raise ValueError("Unknown check, sample or session")
        unique(checks, (r["session_id"], r["report_id"], r["unit_id"], dim))
        reports.add(r["report_id"])
        if verdict not in {"pass", "fail", "unresolved"} or r["corrected"] not in {"yes", "no"}:
            raise ValueError("Invalid check outcome")
        if r["corrected"] == "yes" and verdict != "fail":
            raise ValueError("Only a failed original can be corrected")
        if (verdict != "pass" or r["issue_id"] != "NA") and r["issue_id"] not in issues:
            raise ValueError("Missing issue for check")
        if verdict != "unresolved" and r["locator"] in {"NA", "NR", "PENDING"}:
            raise ValueError("A resolved check needs a source locator")
        scores[sample, dim, verdict] += 1
        scores[sample, dim, "corrected"] += int(r["corrected"] == "yes")
    agreement = Counter()
    for r in read(folder, "pairs"):
        stage, a, b = r["stage"], r["decision_a"], r["decision_b"]
        unique(pairs, (r["report_id"], stage))
        if stage not in {"title_abstract", "full_text"} or {a, b} - DECISIONS:
            raise ValueError("Invalid screening pair")
        agreement[stage, "same"] += int(a == b)
        agreement[stage, "total"] += 1
        agreement[stage, "unclear"] += int(bool({a, b} & {"uncertain", "inaccessible"}))
    lines = [f"Sessions {len(sessions)} | Human checks {len(checks)} | "
             f"Report editions checked {len(reports)} | Screening pairs {len(pairs)}"]
    for sample in SAMPLES:
        for dim in DIMENSIONS:
            good, bad, pending, corrected = (scores[sample, dim, k] for k in
                                             ("pass", "fail", "unresolved", "corrected"))
            if good + bad + pending:
                lines.append(f"{sample} {dim} | passed {rate(good, good+bad)} | unresolved {pending} "
                             f"| corrected among failures {rate(corrected, bad)}")
    for stage in ("title_abstract", "full_text"):
        total = agreement[stage, "total"]
        if total:
            lines.append(f"{stage} agreement {rate(agreement[stage, 'same'], total)} "
                         f"| uncertain or inaccessible pairs {agreement[stage, 'unclear']}")
    lines.append(f"Issues open {states['open']} | escalated {states['escalated']} | resolved {states['resolved']}")
    for key, values in resources.items():
        known = [v for v in values if v is not None]
        subtotal = str(sum(known)) if known else "unmeasured"
        lines.append(f"{key} recorded subtotal {subtotal} | known for {len(known)}/{len(values)} sessions")
        verified = sum(scores[s, "support", "pass"] for s in SAMPLES)
        if reports and len(known) == len(values):
            lines.append(f"{key} per checked edition {sum(known)/len(reports):.2f}")
        if verified and len(known) == len(values):
            lines.append(f"{key} per passing support check {sum(known)/verified:.2f}")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "summary"))
    if parser.parse_args().action == "init":
        initialise(HOME)
    print(summary(HOME))
