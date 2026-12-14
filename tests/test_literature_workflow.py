"""Fictional workflow records only. Never read live review logs."""
import csv
from pathlib import Path
from runpy import run_path

import pytest

LOG = run_path(str(Path(__file__).resolve().parents[1] / "research/literature/workflow_log.py"))
initialise, summary = LOG["initialise"], LOG["summary"]


def append(folder, file, *fields):
    with (folder / (file + ".csv")).open("a", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerow(fields)


def session(folder, key="S1", minutes=15, cost=3):
    append(folder, "sessions", key, "2026-12-13", "A", "fixture", "NR", "NR",
           "v1", "NA", "fiction", "illustration", minutes, cost, "test")


def check(folder, unit, verdict, issue="NA", corrected="no", sample="critical"):
    append(folder, "checks", "S1", "MR0001", unit, "support", sample, "human",
           "fictional table", verdict, corrected, issue)


def test_empty_and_repeated_init(tmp_path):
    initialise(tmp_path)
    assert "Human checks 0" in summary(tmp_path)
    assert "unmeasured" in summary(tmp_path)
    session(tmp_path)
    notes = tmp_path / "NOTES.md"
    notes.write_text("Existing private notes")
    initialise(tmp_path)
    assert notes.read_text() == "Existing private notes"
    assert "Sessions 1" in summary(tmp_path)


def test_original_failure_stays_visible(tmp_path):
    initialise(tmp_path)
    session(tmp_path)
    for key, status in (("I1", "resolved"), ("I2", "open")):
        append(tmp_path, "changes", "2026-12-13", key, "unit", "claim", "error", "source",
               "review", "human", "later", status, "lesson")
    check(tmp_path, "1", "pass")
    check(tmp_path, "2", "fail", "I1", "yes")
    check(tmp_path, "3", "unresolved", "I2")
    check(tmp_path, "4", "pass", sample="sampled")
    append(tmp_path, "pairs", "MR0001", "full_text", "include", "exclude")
    append(tmp_path, "pairs", "MR0002", "full_text", "uncertain", "uncertain")
    report = summary(tmp_path)
    assert "critical support | passed 1/2 (50.0%) | unresolved 1" in report
    assert "corrected among failures 1/1" in report
    assert "sampled support | passed 1/1" in report
    assert "agreement 1/2 (50.0%) | uncertain or inaccessible pairs 1" in report
    assert "cost_gbp per passing support check 1.50" in report
    assert "active_minutes per checked edition 15.00" in report
    session(tmp_path, "S2", 5, "NR")
    assert "cost_gbp per" not in summary(tmp_path)
    assert "active_minutes per checked edition 20.00" in summary(tmp_path)


@pytest.mark.parametrize("cost", ["NaN", "-1", "Inf", "free"])
def test_bad_cost(tmp_path, cost):
    initialise(tmp_path)
    session(tmp_path, cost=cost)
    with pytest.raises(ValueError):
        summary(tmp_path)


def test_missing_issue_and_duplicate(tmp_path):
    initialise(tmp_path)
    session(tmp_path)
    check(tmp_path, "1", "pass")
    check(tmp_path, "2", "fail")
    with pytest.raises(ValueError, match="Missing issue"):
        summary(tmp_path)
    session(tmp_path)
    with pytest.raises(ValueError, match="Duplicate"):
        summary(tmp_path)
