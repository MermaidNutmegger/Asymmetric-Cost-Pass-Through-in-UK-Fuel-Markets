"""Read-only expansion of the 13 December draft. No runner, seed or market reads."""
import csv
from copy import deepcopy
from dataclasses import asdict, dataclass
from hashlib import sha256
from itertools import product
from pathlib import Path

from . import config, experiment, scenarios

PAIR_FILE = Path(__file__).resolve().parents[3] / "docs/qualification-pairs.csv"
FUELS = ("petrol", "diesel")
STRUCTURES = {
    "stable": scenarios.Structure("stable"),
    "step": scenarios.Structure("step", (580,), (6.,)),
    "two": scenarios.Structure("two", (360, 820), (6., -4.)),
    "low": scenarios.Structure("step", (580,), (6.,), .85),
    "high": scenarios.Structure("step", (580,), (6.,), 1.15),
    "ramp": scenarios.Structure("ramp", (480, 680), (6.,)),
    "slope": scenarios.Structure("slope", (580,), (.15,)),
}
CALIBRATIONS = {"A": (.30, -.15, .12666632810322648),
                "B": (.45, -.25, .1258078424412163)}
ZERO = {"symmetric", "offset", "offset_large"}
OTHER = {"up", "down", "short", "correction", "plus4", "minus4"}


@dataclass(frozen=True)
class Candidate:
    first_stage: str = "onestep"
    break_rule: str = "one"
    model: str = "C"
    threshold: str = "zero"


def read_pairs(path=PAIR_FILE):
    """Validate the proposed schedule without any outcome generation."""
    expected = set(range(101, 127)) | {201, 202}
    pairs = {}
    with path.open(encoding="utf8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["id", "stage", "benchmark", "calibration", "structure", "rho", *FUELS]:
            raise ValueError("Unexpected pair header")
        for row in reader:
            i = int(row["id"])
            if i in pairs or i not in expected or None in row:
                raise ValueError("Unexpected or duplicate pair")
            stage = "both" if i <= 106 else "final" if i <= 126 else "diagnostic"
            if row["stage"] != stage or row["benchmark"] != ("brent" if i >= 201 else "refined"):
                raise ValueError("Wrong stage or cost path")
            if row["calibration"] not in CALIBRATIONS or row["structure"] not in STRUCTURES:
                raise ValueError("Unknown calibration or structure")
            if float(row["rho"]) not in (0., .5, .8):
                raise ValueError("Unknown correlation")
            if any(row[f] not in (ZERO if stage != "final" else ZERO | OTHER) for f in FUELS):
                raise ValueError("Unexpected scenario")
            pairs[i] = row
    if set(pairs) != expected:
        raise ValueError("Incomplete pair list")
    return pairs


def cell(row, fuel):
    """Translate a human-readable boundary label into the underlying paired shocks."""
    if fuel not in FUELS:
        raise ValueError("Unknown fuel")
    scale, theta, strength = CALIBRATIONS[row["calibration"]]
    benchmark = ("gasoline" if fuel == "petrol" else "ulsd") if row["benchmark"] == "refined" else "brent"
    label = row[fuel]
    case = {"plus4": "up", "minus4": "down"}.get(label, label)
    return experiment.Cell(int(row["id"]), fuel, benchmark, case, STRUCTURES[row["structure"]],
                           .59, scale, theta, float(row["rho"]), strength if case != label else .30)


def assignments(pairs):
    """No final estimator is specified until the independent screen has been reviewed."""
    for i, fuel in product(range(101, 107), FUELS):
        for stage in ("onestep", "static", "unit", "differences"):
            if stage != "differences" or fuel == "petrol":
                yield "screen", Candidate(stage), cell(pairs[i], fuel)
    diagnostics = [(102, Candidate(break_rule="stable")), (103, Candidate(break_rule="two")),
                   (103, Candidate(break_rule="select")), (106, Candidate(model="C/S")),
                   (101, Candidate(threshold="estimate")), (201, Candidate()), (202, Candidate())]
    for (i, candidate), fuel in product(diagnostics, FUELS):
        yield "diagnostic", candidate, cell(pairs[i], fuel)
    for i, fuel in product(range(101, 127), FUELS):
        yield "final", None, cell(pairs[i], fuel)


def summary(path=PAIR_FILE):
    jobs = list(assignments(read_pairs(path)))
    if len(jobs) != len(set(jobs)):
        raise ValueError("Duplicate assignment")
    result = {"pairs_sha256": sha256(path.read_bytes()).hexdigest()}
    for key in ("screen", "diagnostic", "final"):
        count = sum(stage == key for stage, _, _ in jobs)
        samples, draws = (500, 399) if key == "final" else (200, 199)
        result[key] = dict(cells=count, samples=count*samples, draws=count*samples*draws)
    return result


def verify_bundle(identities, stage, *, pair_digest, cost_digests, finalists=None, path=PAIR_FILE):
    """Compare proposed run headers against a separately retained draft and input pins.

    Only inspect metadata. Do not read a seed, launch a job or accept a partial set.
    Finalists map fuel to (stage name, interval). Omitted fuels have no survivor.
    """
    from . import runner

    if stage not in ("screen", "final") or (stage == "final") != bool(finalists):
        raise ValueError("Expected finalists only for final validation")
    if pair_digest != sha256(path.read_bytes()).hexdigest():
        raise ValueError("Pair manifest differs from the supplied digest")
    expected = set()
    for purpose, candidate, spec in assignments(read_pairs(path)):
        if stage == "screen" and purpose != "final":
            expected.add((candidate, "compare", spec))
        if stage == "final" and purpose == "final" and spec.fuel in finalists:
            first, interval = finalists[spec.fuel]
            if (first not in ("onestep", "static", "unit", "differences")
                    or (first == "differences" and spec.fuel != "petrol")
                    or interval not in ("basic", "percentile", "studentised")):
                raise ValueError("Invalid finalist")
            expected.add((Candidate(first), interval, spec))
    if not expected or (finalists and set(finalists) - set(FUELS)):
        raise ValueError("Missing eligible fuel or unknown finalist")
    base = config.load()
    sources = runner._sources()
    versions = None
    for header in identities:
        plan = header["plan"]
        if (plan["stage"] != stage or plan["hypothesis"] != "area" or not plan["cells"]
                or plan["samples"] != base["validation"][stage+"_samples"]
                or plan["draws"] != (199 if stage == "screen" else base["validation"]["final_draws"])):
            raise ValueError("Incompatible run design")
        if stage == "final":
            commitment = (config.PATH.parent/"validation-final.sha256").read_text().strip()
            if header.get("commitment") != commitment:
                raise ValueError("Incorrect public commitment")
        if versions is None:
            versions = header["versions"]
        if header["versions"] != versions or header["sources"] != sources:
            raise ValueError("Incompatible software")
        pins = {s["benchmark"] for s in plan["cells"]}
        if (not pins <= set(cost_digests)
                or header["costs"] != {k: cost_digests[k] for k in pins}):
            raise ValueError("Incorrect cost path digest")
        n = header["settings"]["national"]
        candidate = Candidate(n["first_stage"], n["break_rule"], n["model"], n["threshold"])
        settings = deepcopy(base)
        settings["national"].update(asdict(candidate), interval=n["interval"])
        if (header["settings"] != settings or header["spec_hash"]
                != runner._hash(runner._json([plan, settings]).encode())):
            raise ValueError("Unplanned settings or metadata change")
        for item in plan["cells"]:
            key = candidate, n["interval"], runner._cell(item)
            if key not in expected:
                raise ValueError("Duplicate or unexpected assignment")
            expected.remove(key)
    if expected:
        raise ValueError("Missing assignments")


if __name__ == "__main__":
    print(summary())
