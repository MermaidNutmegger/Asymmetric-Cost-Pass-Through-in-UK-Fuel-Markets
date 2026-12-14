"""Proposed scoring only. No dispatch, seed handling or automatic promotion."""
from collections import Counter

import numpy as np
from statsmodels.stats.proportion import proportion_confint

from . import audit, config, inference, preview

FUELS = ("petrol", "diesel")
SECONDARY = tuple((fuel, cost, h) for cost in ("refined", "brent") for fuel in FUELS
                  for h in (("H1", "H2", "H3") if cost == "refined"
                            else ("area", "H1", "H2", "H3")))


def decision(row, method, cfg):
    """Reconstruct a candidate's distribution even when compare lost a scale."""
    if method not in ("basic", "percentile", "studentised"):
        raise ValueError("Expected a single interval method")
    if row["withheld"]:
        return None
    point, values = row["point"], np.asarray(row["values"], float)
    failures = row["failures"]
    if (type(failures) is not int or failures < 0 or values.ndim != 1
            or len(values) + failures != row["draws"] or failures != sum(row["reasons"].values())
            or not np.isfinite(point) or not np.isfinite(values).all()):
        raise ValueError("Inconsistent bootstrap record")
    if "failed_indices" in row:
        lost = row["failed_indices"]
        if (len({i for i, _ in lost}) != failures or len(lost) != failures
                or any(type(i) is not int or not 0 <= i < row["draws"] for i, _ in lost)
                or Counter(reason for _, reason in lost) != row["reasons"]):
            raise ValueError("Inconsistent failed draw indices")
    scales = np.asarray(row["scales"], float)
    if scales.shape != values.shape:
        raise ValueError("Missing bootstrap scales")
    se = row["scale"]
    if method == "studentised":
        if se is None or not np.isfinite(se) or se <= 0:
            return None
        keep = np.isfinite(scales) & (scales > 0)
        values, scales = values[keep], scales[keep]
    n = cfg["national"]
    if len(values) < 39 or (row["draws"] - len(values))/row["draws"] > n["bootstrap_max_failure_share"]:
        return None
    ci = inference.intervals(point, se or 0., values, scales, n["equivalence_margin"], method)[method]
    return dict(ci, survivors=len(values), interval_excludes_zero=ci["rejects_zero"],
                interval_inside_margin=ci["equivalent"], rejects_zero=ci["p_zero"] <= .05,
                equivalent=bool(ci["equivalent"] and ci["p_equiv"] <= .05))


def indexed(rows, expected, samples):
    """Bind checkpoint rows to explicit (cell number, fuel) keys before pairing."""
    keys = list(expected)
    expected = set(keys)
    if not expected or len(keys) != len(expected) or type(samples) is not int or samples < 1:
        raise ValueError("Invalid expected sample ledger")
    found = {}
    for row in rows:
        key = row["cell"], row["fuel"]
        i = row["sample"]
        if (type(key[0]) is not int or key not in expected or type(i) is not int
                or not 0 <= i < samples or (key, i) in found):
            raise ValueError("Unexpected or duplicate sample")
        found[key, i] = row
    if len(found) != len(expected)*samples:
        raise ValueError("Incomplete sample ledger")
    return {k: [found[k, i] for i in range(samples)] for k in sorted(expected)}


def family(pvalues, nulls, order):
    """Bounds on the event of a false rejection with unknown benchmark nulls."""
    if set(pvalues) != set(order) or set(nulls) != set(order) or len(set(order)) != len(order):
        raise ValueError("Family slots do not match")
    if any(x is not None and not isinstance(x, (bool, np.bool_)) for x in nulls.values()):
        raise ValueError("Null membership must be true, false or unknown")
    adjusted = dict(zip(order, inference.holm_slots([pvalues[k] for k in order])))
    rejected = {k for k, p in adjusted.items() if p is not None and p <= .05}
    known = any(nulls[k] is not None and nulls[k] for k in rejected)
    possible = known or any(nulls[k] is None for k in rejected)
    return dict(adjusted=adjusted, known_error=known, possible_error=possible,
                unidentified=sum(v is None for v in nulls.values()),
                unavailable=sum(v is None for v in adjusted.values()))


def paired(rows, number, methods, truths, cfg=None):
    """Proposed final two-fuel gates. Only explicitly absent fuels are structural."""
    cfg = cfg or config.load()
    n = cfg["validation"]["final_samples"]
    if not methods or set(methods) != set(truths) or not set(methods) <= set(FUELS):
        raise ValueError("Unmatched finalists")
    ledger = indexed(rows, [(number, f) for f in methods], n)
    details = {f: _summarise(ledger[number, f], m, truths[f], "final", cfg)
               for f, m in methods.items()}
    summaries = {f: entry[0] for f, entry in details.items()}
    if any(s["withheld"] for s in summaries.values()):
        return dict(cells=summaries, complete=False)
    report = dict(cells=summaries, complete=True)
    margin = cfg["national"]["equivalence_margin"]
    for name, test in (("zero", lambda v: abs(v) < 1e-9),
                       ("equiv", lambda v: abs(v) >= margin-1e-9)):
        nulls = {f: f in methods and test(truths[f]) for f in FUELS}
        if not any(nulls.values()):
            continue
        errors = 0
        for i in range(n):
            p = dict.fromkeys(FUELS)
            for f in methods:
                d = details[f][1][i]
                p[f] = d["p_" + name]
                if name == "equiv" and not d["interval_inside_margin"]:
                    p[f] = 1.
            errors += family(p, nulls, FUELS)["known_error"]
        report[name] = audit.size_gate(errors, n, "final", cfg)
    return report


def final_gates(reports, fuels, path=preview.PAIR_FILE):
    """Combine per-pair draft gates without making a second selection.

    Derive the expected family IDs from the draft rather than the observed
    outcomes. Missing required reports or tests are never silently dropped.
    """
    fuels = set(fuels)
    if not fuels or not fuels <= set(FUELS) or set(reports) != set(range(101, 127)):
        raise ValueError("Incomplete final design")
    pairs = preview.read_pairs(path)
    zero_ids = {i for i in reports if any(pairs[i][f] in preview.ZERO for f in fuels)}
    outside = {"plus4", "minus4", "up", "down", "correction"}
    equivalence_ids = {i for i in reports if any(pairs[i][f] in outside for f in fuels)}
    for i, entry in reports.items():
        if set(entry["cells"]) != fuels:
            raise ValueError("Changing finalist set")
        if entry["complete"]:
            if ("zero" in entry) != (i in zero_ids) or ("equiv" in entry) != (i in equivalence_ids):
                raise ValueError("Family assignment mismatch")
        for f in fuels:
            cell = entry["cells"][f]
            if not cell["withheld"] and ("equivalence" in cell) != (pairs[i][f] in outside):
                raise ValueError("Missing or unexpected marginal equivalence test")
        if entry["complete"] != all(not c["withheld"] for c in entry["cells"].values()):
            raise ValueError("Inconsistent failure accounting")
    def failed(key, required):
        return sorted(i for i in required if not reports[i]["complete"] or not reports[i][key]["passed"])
    zero_failed = failed("zero", zero_ids)
    equivalence_failed = failed("equiv", equivalence_ids)
    result = {}
    for fuel in sorted(fuels):
        marginal = sorted(i for i, entry in reports.items() if not entry["cells"][fuel]["passed"])
        boundary = sorted(i for i, entry in reports.items() if pairs[i][fuel] in outside
                          and not entry["cells"][fuel].get("equivalence", {"passed": False})["passed"])
        result[fuel] = dict(marginal_failed=marginal, boundary_failed=boundary,
                            primary=not (marginal or zero_failed),
                            equivalence=not (marginal or boundary or equivalence_failed))
    return dict(fuels=result, zero_family_failed=zero_failed,
                equivalence_family_failed=equivalence_failed)


def cell_summary(rows, method, truth, stage, cfg=None):
    """One complete ordered cell. Incomplete inference cannot earn a pass."""
    return _summarise(rows, method, truth, stage, cfg or config.load())[0]


def _summarise(rows, method, truth, stage, cfg):
    if stage not in ("screen", "final") or not np.isfinite(truth):
        raise ValueError("Invalid scoring stage or truth")
    n = cfg["validation"][stage + "_samples"]
    if not rows:
        raise ValueError("Empty cell")
    key = rows[0]["cell"], rows[0]["fuel"]
    rows = indexed(rows, [key], n)[key]
    valid = [r for r in rows if "sample_error" not in r]
    budget = 199 if stage == "screen" else cfg["validation"]["final_draws"]
    if any(r["draws"] != budget for r in valid):
        raise ValueError("Incorrect draw budget")
    if any(len({r.get(k) for r in valid}) > 1 for k in ("settings_sha256", "benchmark")):
        raise ValueError("Mixed settings or benchmarks")
    if any(not r["withheld"] and "sample_error" in r for r in rows):
        raise ValueError("Sample errors must be withheld")
    if any(not np.isclose(r["area_truth"], truth, atol=1e-9, rtol=0)
           for r in rows if "sample_error" not in r):
        raise ValueError("Mismatched truth")
    results = [decision(r, method, cfg) for r in rows]
    withheld = results.count(None)
    out = dict(withheld=withheld, errors=sum("sample_error" in r for r in rows),
               total=n, passed=False, failed_draws=sum(r["failures"] for r in valid),
               unresolved_bg=sum(r.get("diagnostic_passed") is False for r in valid),
               refits_unresolved_bg=sum(not s[3] for r in valid for s in r.get("selection", ())),
               break_counts=dict(Counter(len(r["cuts"]) for r in valid if "cuts" in r)),
               failed_samples=dict(Counter(r["sample_error"] for r in rows if "sample_error" in r)))
    if withheld:
        return out, results
    points = np.array([r["point"] for r in rows])
    bounds = np.array([d["ci95"] for d in results])
    reject = sum(d["rejects_zero"] for d in results)
    misses = sum(d["interval_excludes_zero"] for d in results)
    covered90 = sum(d["ci90"][0] <= truth <= d["ci90"][1] for d in results)
    covered95 = int(np.count_nonzero((bounds[:, 0] <= truth) & (truth <= bounds[:, 1])))
    out.update(bias=float(points.mean()-truth), width=float(np.diff(bounds, axis=1).mean()),
               rejections=reject, misses=misses,
               coverage90=covered90/n, coverage90_wilson=proportion_confint(covered90, n, method="wilson"),
               coverage95_wilson=proportion_confint(covered95, n, method="wilson"),
               scale_exclusions=sum(len(r["values"])-d["survivors"] for r, d in zip(rows, results)),
               equivalence_disagreements=sum(d["interval_inside_margin"] != (d["p_equiv"] <= .05)
                                             for d in results),
               disagreements=sum(d["interval_excludes_zero"] != d["rejects_zero"] for d in results))
    if abs(truth) < 1e-9:
        out["raw"] = audit.size_gate(reject, n, stage, cfg)
    if stage == "screen":
        if abs(truth) >= 1e-9:
            raise ValueError("Screening requires zero area")
        out["passed"] = out["raw"]["passed"] and audit.size_gate(misses, n, stage, cfg)["passed"]
    else:
        out.update(audit.evaluate(points, bounds, truth, cfg))
        out["passed"] &= out.get("raw", {}).get("passed", True)
        if abs(truth) >= cfg["national"]["equivalence_margin"] - 1e-9:
            out["equivalence"] = audit.size_gate(sum(d["equivalent"] for d in results), n, stage, cfg)
    return out, results


def rank(candidates, fuel):
    """Return the proposed screen ranking. No automatic dispatch or final access."""
    if fuel not in FUELS:
        raise ValueError("Unknown fuel")
    stages = ("onestep", "static", "unit") + (("differences",) if fuel == "petrol" else ())
    methods = ("basic", "percentile", "studentised")
    if set(candidates) != {(s, m) for s in stages for m in methods}:
        raise ValueError("Missing candidate")
    scores = {}
    for (s, m), cells in candidates.items():
        if set(cells) != set(range(101, 107)):
            raise ValueError("Missing screen cell")
        if all(c["passed"] for c in cells.values()):
            scores[s, m] = (s == "differences", max(abs(c["bias"]) for c in cells.values()),
                            max(abs(c["raw"]["rate"]-.05) for c in cells.values()),
                            np.mean([cells[i]["width"] for i in sorted(cells)]),
                            stages.index(s), methods.index(m))
    return sorted(scores, key=scores.get)
