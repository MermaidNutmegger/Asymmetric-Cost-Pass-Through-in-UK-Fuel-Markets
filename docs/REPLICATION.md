# Replication from a clean checkout

Use Python 3.12 and the locked environment in the [README](../README.md). Run commands from the repository root. No station history, browser or account is required for the national work.

## Environment and resources

Use a fresh virtual environment. [requirements.lock](../requirements.lock) pins the package versions. Run `python -m pytest -W error` for the software checks. Contributors can install the local secret scanner with `pre-commit install`.

The offline peak check needs only the installed environment and the two included files. The chart and diagnostics require additional editions. Break searches can take several minutes. The station audit also needs space for a private Git mirror. Full validation runtime, peak memory and disk usage have yet to be measured. Benchmark the selected plan with its worker count, CPU, RAM, operating system and software versions before extrapolating from a short session.

## Reproduction order

Stop after step 1 for the offline check. Run steps 2–4 in order for the national outputs. Step 5 is separate and optional.

1. `python -m rf.replication` reads the frozen two DESNZ releases. Only these two DESNZ CSVs are bundled under fixtures/desnz, unchanged under OGL v3.0. Their original filenames and digests appear in SOURCES. The offline check recomputes dates and prices directly from the dated taxes. It uses printed dates so it remains independent of the holiday calendar.
2. `python -m rf.replication --all` verifies every national input against [the edition manifest](../src/rf/editions.json) and the [provenance log](SOURCES.md). For EIA pages, if the HTML hash changes, require the original series title, units and a second pinned digest of the parsed series through 8 December 2026. The parser excludes later observations even after a successful match. D7BT uses June 2006 through October 2026. England and Wales holiday dates use Birmingham for 2003–20 and GOV.UK for 2021–26. Subsequent releases can extend these files without changing the historical sample. Revisions and omissions inside each window still fail. The new raw hash must still be logged. Verification includes a bounded private Bank of England request through 10 December 2026. A publisher may replace a historical release. Reuse an exact, logged private copy if available. A hash identifies the right bytes but cannot recover them.
3. `python -m rf.overview` writes the national comparison and processed weekly data. The original `*_pretax` values use printed labels. The `*_survey` values and gaps use reconstructed dates and the earlier information cutoff. D15 retains printed dates where a tax rate would change. The two dates around tax changes need sensitivity analysis.
4. `python -m rf.groundwork` reproduces the initial printed-label tests. `python -m rf.breaks` writes the revised tests under data/processed/groundwork/prior_close, all candidate profiles, selected minima and break-aware unit-root diagnostics. This can take several minutes. KPSS reports bounds where the table ends.
5. For the private archive audit only, `python -c "from rf.archive_audit import acquire; acquire()"` creates a **new** bare mirror under ignored data/raw. Do this once, only where local storage is permitted. Never update the frozen mirror. Run `python -m rf.archive_audit` for the revision summary and brand mapping, then `python -m rf.quote_audit` for the lost-cut and arbitrary-group diagnostics and `python -m rf.design_power` for a synthetic noise calculation using market shocks. No archive rows enter the official database.

The manifest fixes the analytical editions. A generic download of today's data may differ. New retrievals append local log entries, so review changes before staging. Keep inputs private unless their publication is explicitly authorised.

## Optional independent check

Run `python -c "from rf.breaks import export_checks; export_checks()"` in the project environment. Then run `uv run --no-project --python 3.12 --with arch==9.0.0 python scripts/check_cointegration.py` in isolation. This checks petrol and Brent with Phillips–Ouliaris Zt, an intercept, Bartlett kernel and automatic bandwidth. It does not affect eligibility. The three inputs use printed timing, rolling every holiday and the D15 exception respectively. Keep the generated input files private.

Compare charts across machines by their rendered pixels and underlying series. PNG metadata can change the file hash without changing the picture.

## Output index

| Output | Command after setup | Where to look |
|---|---|---|
| README peak dates and values | `python -m rf.replication` | Terminal, petrol 106.675 on 4 July 2022 and diesel 113.750 on 12 October 2026 |
| README chart and underlying series | `python -m rf.overview` after step 2 | `reports/national.png` and `data/processed/weekly.parquet` |
| Initial diagnostics | `python -m rf.groundwork` | `data/processed/groundwork/` |
| Revised timing and break diagnostics | `python -m rf.breaks` | `data/processed/groundwork/prior_close/` |

The peak check uses the DESNZ labels. The chart uses reconstructed survey dates. Both retain the printed dates for 31 August 2009 and 3 January 2011 under [decision D15](DECISIONS.md). The lower panel subtracts the previous seven calendar days’ mean Brent cost from each pre-tax pump price. Running the chart command replaces the local figure.

## Randomness and validation

The [candidate configuration](../config/validation.toml) records the method settings and default seed. The [four-sample demo](../config/validation-demo.json) uses a separate seed. Follow the [runner instructions](VALIDATION_RUNNER.md) to pause, resume and check saved samples. The demo deliberately withholds intervals. Its runtime cannot establish the cost of qualification.

The [SHA-256 commitment](../config/validation-final.sha256) allows a later check of the private final seed. The digest alone cannot reproduce the random stream. The final simulation plan and confirmatory estimates are pending. Preserve the plan, settings, input hashes, code revision and software versions for each run.

## Programme guide

Paths below are relative to [src/rf](../src/rf) unless otherwise linked.

| Task | Modules |
|---|---|
| National inputs and verification | `national.py`, `provenance.py`, `replication.py`, `editions.json` |
| Taxes, calendar alignment and chart | `costs.py`, `overview.py` |
| Time-series diagnostics | `groundwork.py`, `breaks.py`, [independent check](../scripts/check_cointegration.py) |
| Official collection and separate archive checks | [daily runner](../src/rf/daily.py), `fuel_api.py`, `fallback.py`, `collector.py` |
| Private station audits and design calculations | `archive_audit.py`, `quote_audit.py`, `unit_audit.py`, `design_power.py` |
| Synthetic experiments and inference | [validation package](../src/rf/validation), including `experiment.py`, `ecm.py`, `inference.py` and `runner.py` |

See the [source register](SOURCES.md) for access terms and the [collection guide](COLLECTION.md) for station history. A new archive mirror can include later revisions. Record the revision range and source before comparing audits. Private station files are excluded from the public replication package.
