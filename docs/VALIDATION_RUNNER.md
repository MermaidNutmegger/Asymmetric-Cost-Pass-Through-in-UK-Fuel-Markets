# Running synthetic validation in bounded sessions

The runner never schedules a job. The only plan supplied here is a four-sample **demo**. It invents both cost and retail paths, uses a dedicated seed and deliberately withholds all intervals because it requests only three draws per sample. It cannot qualify a method.

## Try the demo

From the repository root in the activated Python environment, run these commands in order.

```powershell
python -m rf.validation.runner run demo --plan config/validation-demo.json --workers 2 --max-new 2
python -m rf.validation.runner status demo
python -m rf.validation.runner run demo --plan config/validation-demo.json --workers 1
```

The first call should save two samples. The last should resume at two and finish at four. Repeating a completed run with the same identity returns immediately. To repeat a demo from scratch, choose a fresh name.

## Pause, resume and monitor

- Press Ctrl+C once or run `python -m rf.validation.runner pause demo` in a second terminal. Replace demo with the run name. The runner stops assigning samples, lets in-flight samples finish and commits each one. Do not close the terminal until the runner returns if you want to keep those samples.
- Resume with the same name, plan and settings. The number of workers may change. By default the runner uses one worker. Each child uses a single numerical-library thread.
- `--max-new 20` caps newly dispatched samples. `--minutes 60` stops dispatch after one hour. This is a soft time budget. A slow in-flight sample can finish later. The estimate printed after each sample ignores future variation in work per sample.
- `status` reports saved, withheld and failed counts. Saved includes withheld samples. Completion means every requested sample has a record. It makes no claim about statistical validity.
- Keep the local folder under `data/processed/validation/<name>` private. A single writer uses SQLite transactions. After power loss or a worker crash, restart the same command. Uncommitted samples repeat with the same seed. A numerical failure stored as a withheld record stays in the denominator. Investigate errors before interpreting any results.
- Checks cover the plan, settings and input hashes, validation source files, software versions, and compressed result checksums. Mismatches stop resume. Preserve the original run and investigate rather than changing the metadata. Use `runner.records` with a read-only connection to results.sqlite to obtain ordered, verified rows.

## Before qualification

The [engineering notes](QUALIFICATION_ENGINEERING.md) describe the experimental options and the [draft assignments](qualification-pairs.csv). To check counts without opening data or starting workers use `python -m rf.validation.preview`. The preview is a development aid. No stage is approved by running it. For software checks use `python -m pytest -q -W error tests/validation`. For single-process timing of the numerical routines use `python scripts/benchmark_validation_kernels.py`.

New records include per-draw failure indices, scales and fitted response paths for area calculations. No new identity can resume an older code version. Old demonstration records can still be inspected with `status`. The experimental review code expects the expanded fields and must not be used to score old demonstrations.

A future plan must specify the stage, hypothesis, sample count, draws and cells. Each cell contains an explicit structural scenario and calibration. Pair fuels using a common cell number and correlation. The benchmark field in a demo is a label only. Conventional screening and final runs use frozen market cost paths and simulated retail prices. No pooled warp-speed screening is implemented. The final stage requires fixed interval settings and the committed private seed. Do not start until the [validation decisions](VALIDATION.md) are frozen. This runner executes a supplied design. It cannot decide which design is defensible.

## What changed computationally

For a candidate split, remove each segment's mean. In model C a single slope fits the pooled centred cross-products. In C/S each segment has its own slope. Prefix sums recover these quantities for every admissible split. Refit each winning design with the original least-squares solver. If rankings are close or the design appears ill-conditioned, use the reference search. Calibration batches 32 simulated paths at a time, with the same random stream, initial residual and 199 draws by default. No critical-value lookup or previously selected break replaces a draw.

BIC selection uses a QR decomposition of the full design and response on the common lag window. Orthogonal transformations preserve the residual norm. For each cost order, nested price lags are evaluated from the rotated response. The final regression still uses the original observations. Near ties, tiny residual norms and poorly conditioned systems revert to the original fits.

The reference functions remain available for direct comparison. Run `python -m pytest -q -W error tests/validation/test_engineering.py`. The tests compare exhaustive scores, selected cuts, calibration output, lag choices and refitted bootstrap paths. They also exercise pausing, changed worker counts, concurrent writer exclusion, altered plans and corrupt records. Agreement on tested cases is evidence about numerical implementation, not statistical size or power.
