"""Bounded process pool with deterministic sample IDs and durable sample checkpoints."""
import argparse
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
from contextlib import closing, contextmanager
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import platform
import signal
import sqlite3
import sys
import time
import zlib

import numpy as np
import pandas as pd
import scipy
import statsmodels

from rf.provenance import REPO_ROOT
from . import audit, config, experiment, scenarios

HOME = REPO_ROOT / "data/processed/validation"
THREADS = ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS")


def _json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False,
                      default=lambda a: a.tolist() if isinstance(a, np.ndarray) else a.item())


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _cell(spec):
    required = {"number", "fuel", "benchmark", "case", "structure", "noise_sd", "scale", "theta", "rho"}
    if not isinstance(spec, dict) or set(spec) - {"strength"} != required:
        raise ValueError("Unexpected or missing cell field")
    s = spec["structure"]
    if not isinstance(s, dict) or "form" not in s or set(s) - {"form", "dates", "sizes", "slope"}:
        raise ValueError("Unexpected structural parameter")
    if any(type(k) is not int for k in s.get("dates", ())):
        raise ValueError("Break dates must be integer indices")
    if type(spec["number"]) is not int or not 0 <= spec["number"] < 2**32:
        raise ValueError("Cell number must be a nonnegative 32-bit integer")
    values = [spec[k] for k in ("noise_sd", "scale", "theta", "rho")]
    values.extend([spec.get("strength", .30), s.get("slope", 1.), *s.get("sizes", ())])
    if any(type(x) not in (int, float) or not np.isfinite(x) for x in values):
        raise ValueError("Require finite numerical cell parameters")
    structure = scenarios.Structure(s["form"], tuple(s.get("dates", [])),
                                    tuple(s.get("sizes", [])), s.get("slope", 1.))
    return experiment.Cell(**dict(spec, structure=structure))


def _sources():
    return {p.name: _hash(p.read_bytes()) for p in Path(__file__).parent.glob("*.py")}


def _verify_prepared(identity, cells, costs):
    """Detect in-memory edits between preparation and resume, even on a fresh run."""
    if (cells != [_cell(s) for s in identity["plan"]["cells"]]
            or identity["costs"] != {k: _hash(x.tobytes()) for k, x in costs.items()}
            or identity["sources"] != _sources()
            or identity["spec_hash"] != _hash(_json(
                [identity["plan"], identity["settings"]]).encode())):
        raise ValueError("Prepared run has different plan, costs, settings or code")


def prepare(plan, settings=config.PATH):
    """No seed is opened when inspecting progress or preparing a plan."""
    cfg = config.load(settings)
    v, n = cfg["validation"], cfg["national"]
    if set(plan) != {"stage", "hypothesis", "samples", "draws", "cells"}:
        raise ValueError("Unexpected or missing plan field")
    stage, hypothesis = plan["stage"], plan["hypothesis"]
    if hypothesis not in ("area", "H1", "H2", "H3"):
        raise ValueError("Unknown hypothesis")
    if not isinstance(plan["cells"], list):
        raise ValueError("Expected a list of cells")
    cells = [_cell(spec) for spec in plan["cells"]]
    if not cells or len({(c.number, c.fuel) for c in cells}) != len(cells):
        raise ValueError("Require unique (cell number, fuel) pairs")
    if len({(c.number, c.rho) for c in cells}) != len({c.number for c in cells}):
        raise ValueError("Paired fuel cells must have the same correlation")
    for cell in cells:
        if cell.noise_sd <= 0 or cell.rho not in v["correlations"]:
            raise ValueError("Invalid cell")
        allowed = {"diesel": "ulsd", "petrol": "gasoline"}
        if cell.fuel not in allowed or cell.benchmark not in ("brent", allowed[cell.fuel]):
            raise ValueError("Mismatched cost benchmark")
        if n["first_stage"] == "differences" and (cell.fuel != "petrol" or hypothesis == "H3"):
            raise ValueError("Invalid fallback experiment")
    samples, draws = plan["samples"], plan["draws"]
    if any(type(i) is not int or i <= 0 for i in (samples, draws)):
        raise ValueError("Invalid sample or draw count")
    if stage == "demo":
        if samples > 8 or draws > 10 or len(cells) > 2:
            raise ValueError("Demo exceeds its small test budget")
        # Test data only. Never use the committed seed or a publisher file here.
        source = np.random.default_rng(7021).normal(size=240).cumsum() + 50
        costs = {c.benchmark: source for c in cells}
    elif stage in ("screen", "final"):
        if samples != v[stage + "_samples"] or draws < 39:
            raise ValueError("Incomplete conventional validation plan")
        if stage == "final" and (draws != v["final_draws"] or n["interval"] == "compare"):
            raise ValueError("Final settings must be frozen")
        market = scenarios.market_costs()
        costs = {c.benchmark: market[c.benchmark].to_numpy() for c in cells}
    else:
        raise ValueError("Unknown stage")
    for cell in cells:
        cost = costs[cell.benchmark]
        p, truth = scenarios.generate(cost, np.zeros_like(cost), cell.structure, cell.case,
                                      scale=cell.scale, theta=cell.theta, strength=cell.strength,
                                      horizon=n["horizon_weeks"], shock=n["shock_pence"])
        if not np.isfinite(p).all() or not np.isfinite(truth):
            raise ValueError("Invalid synthetic path or truth")
        cost.flags.writeable = False
    identity = dict(plan=plan, settings=cfg, settings_file=config.digest(settings),
                    costs={k: _hash(x.tobytes()) for k, x in costs.items()},
                    spec_hash=_hash(_json([plan, cfg]).encode()), sources=_sources(),
                    versions=[sys.version, platform.machine(), np.__version__, pd.__version__,
                              scipy.__version__, statsmodels.__version__])
    if stage == "final":
        identity["commitment"] = (config.PATH.parent / "validation-final.sha256").read_text().strip()
    return identity, cells, costs


@contextmanager
def _lease(folder):
    # SQLite releases the writer lock even after an unclean process exit.
    with closing(sqlite3.connect(folder / "lease.sqlite", timeout=0)) as guard:
        try:
            guard.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            raise RuntimeError("Cannot acquire exclusive run lease") from exc
        yield


def _open(folder, identity):
    db = sqlite3.connect(folder / "results.sqlite")
    try:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("CREATE TABLE IF NOT EXISTS meta(id INTEGER PRIMARY KEY, spec TEXT)")
        db.execute("""CREATE TABLE IF NOT EXISTS results(
            cell INTEGER, sample INTEGER, body BLOB, digest TEXT, PRIMARY KEY(cell,sample))""")
        spec = _json(identity)
        with db:
            db.execute("INSERT OR IGNORE INTO meta VALUES(1,?)", (spec,))
        if db.execute("SELECT spec FROM meta WHERE id=1").fetchone()[0] != spec:
            raise ValueError("Checkpoint belongs to different settings, inputs, code or runtime")
        return db
    except BaseException:
        db.close()
        raise


def records(db):
    """Ordered results independent of completion order. Check before skipping any work."""
    identity = json.loads(db.execute("SELECT spec FROM meta WHERE id=1").fetchone()[0])
    plan = identity["plan"]
    if "spec_hash" in identity and identity["spec_hash"] != _hash(_json([plan, identity["settings"]]).encode()):
        raise ValueError("Checkpoint metadata mismatch")
    settings_hash = experiment.settings_hash(identity["settings"])
    for i, sample, body, digest in db.execute("SELECT * FROM results ORDER BY cell,sample"):
        if _hash(body) != digest:
            raise ValueError("Corrupted checkpoint")
        row = json.loads(zlib.decompress(body))
        if (not 0 <= i < len(plan["cells"]) or not 0 <= sample < plan["samples"]
                or (row["index"], row["sample"]) != (i, sample)):
            raise ValueError("Checkpoint key mismatch")
        cell = plan["cells"][i]
        if (row["cell"], row["fuel"]) != (cell["number"], cell["fuel"]):
            raise ValueError("Checkpoint scenario mismatch")
        if "sample_error" not in row and (row["benchmark"] != cell["benchmark"]
                                          or row["draws"] != plan["draws"]
                                          or row["settings_sha256"] != settings_hash):
            raise ValueError("Checkpoint plan mismatch")
        yield row


def _worker_init():
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def _compute(idx, sample, cost, cell, cfg, plan, root):
    # Successful and withheld samples alike are immutable. Retain numerical failures.
    try:
        result = experiment.repetition(cost, cell, cfg, root=root,
                                       stage="screen" if plan["stage"] == "demo" else plan["stage"],
                                       sample=sample, hypothesis=plan["hypothesis"], draws=plan["draws"])
    except (ValueError, FloatingPointError, np.linalg.LinAlgError) as exc:
        result = dict(sample=sample, cell=cell.number, fuel=cell.fuel, withheld=True,
                      sample_error=f"{type(exc).__name__}: {exc}")
    try:
        payload = _json(dict(result, index=idx))
    except ValueError as exc:
        # NaN/Inf cannot enter JSON. Keep the attempt and its identity in the ledger.
        payload = _json(dict(index=idx, sample=sample, cell=cell.number, fuel=cell.fuel,
                             withheld=True, sample_error=f"Invalid numerical record: {exc}"))
    return zlib.compress(payload.encode())


def _save(db, key, body):
    with db:
        db.execute("INSERT INTO results VALUES (?,?,?,?)", (*key, body, _hash(body)))


def _run(db, folder, identity, cells, costs, workers, budget, minutes):
    cfg, plan = identity["settings"], identity["plan"]
    stage = plan["stage"]
    keys = [(i, sample) for sample in range(plan["samples"]) for i in range(len(cells))]
    done = {(row["index"], row["sample"]) for row in records(db)}
    if not done.issubset(keys):
        raise ValueError("Unexpected sample ID")
    todo = [k for k in keys if k not in done]
    if not todo:
        print(f"Complete: {len(keys)}/{len(keys)}")
        return
    if stage == "final":
        root = audit.verify_seed(REPO_ROOT / "secrets/validation-final.bin",
                                 config.PATH.parent / "validation-final.sha256")
    else:
        root = 7021 if stage == "demo" else cfg["national"]["seed"]
    start = time.perf_counter()
    stop = folder / "pause"
    previous = signal.getsignal(signal.SIGINT)
    def pause(*_):
        stop.touch()
    signal.signal(signal.SIGINT, pause)
    pending = {}
    count = completed = 0
    limit = len(todo) if budget is None else min(budget, len(todo))
    print(f"{len(done)}/{len(keys)} saved. Up to {limit} new samples with {workers} workers.", flush=True)
    try:
        with ProcessPoolExecutor(max_workers=workers, initializer=_worker_init,
                                 mp_context=multiprocessing.get_context("spawn")) as pool:
            while pending or count < limit:
                while len(pending) < workers and count < limit and not stop.exists():
                    if minutes is not None and time.perf_counter() - start >= minutes * 60:
                        break
                    i, sample = todo[count]
                    cell = cells[i]
                    job = pool.submit(_compute, i, sample, costs[cell.benchmark], cell, cfg, plan, root)
                    pending[job] = i, sample
                    count += 1
                if not pending:
                    break
                finished, _ = wait(pending, timeout=1, return_when=FIRST_COMPLETED)
                for job in finished:
                    key = pending.pop(job)
                    body = job.result()
                    _save(db, key, body)
                    error = json.loads(zlib.decompress(body)).get("sample_error")
                    if error:
                        print(f"Withheld cell/sample {key}: {error}", file=sys.stderr, flush=True)
                    completed += 1
                    total = completed + len(done)
                    left = (time.perf_counter() - start) * (len(keys) - total) / completed
                    print(f"{total}/{len(keys)} saved, estimated {left/60:.1f} min remaining", flush=True)
    finally:
        signal.signal(signal.SIGINT, previous)
    print("Complete" if len(done) + completed == len(keys) else "Paused at sample boundary")


def run(folder, prepared, workers=1, budget=None, minutes=None):
    if (workers < 1 or (budget is not None and budget < 1) or
            (minutes is not None and (minutes <= 0 or not np.isfinite(minutes)))):
        raise ValueError("Invalid execution limits")
    identity, cells, costs = prepared
    _verify_prepared(identity, cells, costs)
    folder.mkdir(parents=True, exist_ok=True)
    with _lease(folder), closing(_open(folder, identity)) as db:
        (folder / "pause").unlink(missing_ok=True)
        original = {k: os.environ.get(k) for k in THREADS}
        try:
            for key in THREADS:
                os.environ[key] = "1"
            _run(db, folder, identity, cells, costs, workers, budget, minutes)
        finally:
            for key, value in original.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value


def status(folder):
    with closing(sqlite3.connect((folder / "results.sqlite").resolve().as_uri() + "?mode=ro",
                                 uri=True)) as db:
        spec = json.loads(db.execute("SELECT spec FROM meta WHERE id=1").fetchone()[0])
        total = spec["plan"]["samples"] * len(spec["plan"]["cells"])
        count = withheld = errors = 0
        for row in records(db):
            count += 1
            errors += int("sample_error" in row)
            withheld += int(row["withheld"])
    return dict(stage=spec["plan"]["stage"], saved=count, total=total, withheld=withheld,
                sample_errors=errors, pause_requested=(folder / "pause").exists())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "status", "pause"))
    parser.add_argument("name", help="Local run directory name, reused for resume")
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--settings", type=Path, default=config.PATH)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--max-new", type=int)
    parser.add_argument("--minutes", type=float)
    args = parser.parse_args()
    if not args.name.replace("-", "").replace("_", "").isalnum():
        parser.error("Use letters, digits, hyphens and underscores for the name")
    folder = HOME / args.name
    if folder.resolve().parent != HOME.resolve():
        parser.error("Invalid run directory")
    if args.command == "pause":
        if not (folder / "results.sqlite").is_file():
            parser.error("Unknown run")
        (folder / "pause").touch()
        print("Pause requested. In-flight samples will finish.")
        return
    if args.command == "run":
        if not args.plan:
            parser.error("Specify --plan explicitly, including on resume")
        prepared = prepare(json.loads(args.plan.read_text(encoding="utf8")), args.settings)
        run(folder, prepared, args.workers, args.max_new, args.minutes)
    print(_json(status(folder)))


if __name__ == "__main__":
    main()
