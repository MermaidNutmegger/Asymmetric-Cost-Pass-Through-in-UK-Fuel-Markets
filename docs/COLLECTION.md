# Private station collection

I keep the raw CSVs, Parquet files and DuckDB database private. They contain individual station records and can include contact details. See [terms and provenance](SOURCES.md) and [storage decisions](DECISIONS.md).

## Collect and check

From the repository root, install the Python environment in the [README](../README.md). For scheduled checks run `./scripts/collect.ps1 -ArchiveOnly` or `python -m rf.fallback` with the last verified official database available for comparison. No browser is used. I suspended scheduled portal requests after the HTTP 403. The next official route is the email subscription once configured. Keep signed links private, verify the publication label and file before importing, and require 14 consecutive clean official days before relying on continuity.

## Historical browser route (inactive)

For this route only, install Chrome and [Node.js 24.22.3](https://nodejs.org/dist/v24.22.3/) and run `npm ci --ignore-scripts`. This installs [Playwright 1.62.1](https://registry.npmjs.org/playwright/1.62.1) from the lock file. The browser uses the public button without an account.

- Windows PowerShell — run `./scripts/collect.ps1`. The script uses Node on PATH or the extracted official Windows x64 distribution under `.venv-cache/node-v24.22.3-win-x64`.
- Other platforms — activate the environment and run `python -m rf.collector` from the repository root with Node on PATH.

A local scheduler runs at 17:15 UK time with one recovery check at 20:15 UK. Both checks use the independent archive only. A verified same-day repeat is acceptable. Keep the machine and scheduler available. An unattended clone needs its own scheduler. Check for gaps weekly, including after travel or sleep. This is separate from GitHub Actions. If moving to a hosted runner, test public access and private persistence there first. [GitHub documents a 60-day inactivity limit](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows) for public scheduled workflows. Review activity weekly if that hosting choice changes.

The browser clicks the public link and passes the displayed update time and bytes to Python. The portal shows minute precision. Its label can precede individual timestamps by seconds. Retrieval time identifies a capture. Repeated captures of one publication are not independent price observations. Run one collector at a time. Check the log in docs/SOURCES.md and compare hashes before use.

Query data/processed/stations.duckdb with DuckDB.

```sql
SET TimeZone = 'UTC';
SELECT retrieved_utc, published_utc, count(*) AS stations,
       count(DISTINCT "forecourts.node_id") AS distinct_ids, min(source_sha256) AS hash
FROM snapshots GROUP BY retrieved_utc, published_utc ORDER BY retrieved_utc DESC;
```

## Recovery

On 12 December 2026 both the [public access link](https://www.gov.uk/guidance/access-the-latest-fuel-prices-and-forecourt-data-via-api-or-email) and its destination on the developer portal returned HTTP 403 when fetching the CSV access page. The GOV.UK guidance page itself worked. The response gave no cause. Check the [service support page](https://www.gov.uk/guidance/fuel-finder/help-and-support) if failures persist. The runner reports only the HTTP status or stage, never signed URLs. A repeated or older publication label or unchanged file hash fails before a new raw file is written. If the portal fails or repeats a release, the runner tries the [independent archive](https://github.com/matthewgall/fuelfinder-archive). A schema or record validation error on an official file still stops collection. BACKUP ONLY means the official capture is missing. The evening check also uses only the archive.

The backup CSV is in data/raw/fallback and compressed Parquet in data/processed/fallback. Both are private. The filename records the exact archive commit. The collector checks the Git blob, schema, recency of actual price submissions, unique station counts and SHA-256 provenance. It never writes backup records into the official database. Validate a saved copy with rf.fallback.read_backup(path) using its Parquet path. Compare its source_sha256 to an official snapshot hash before considering it reconciled. A matching file is redundant and should not be counted twice. If a match is unavailable, keep the backup separate and report the gap. A station submission, a Git commit and an official publication are distinct events.

If validation fails, inspect the error against the official page and the saved header. Preserve the raw file and log. Never lower a threshold to force a pass. Recheck the source, availability and station composition. For a verified official file only, call `rf.collector.index_snapshot(path, publication_datetime)` with the logged UTC publication time. Replay in retrieval order into a fresh processed directory to rebuild. Replaying the same capture does not append it twice. Times on the first log entry are UK winter time (UTC). Keep a private backup. A missing collection day cannot be inferred from the next snapshot.

## Acceptance checks

| Task | Risk | Verification |
|---|---|---|
| Terms and history | Mislabel third-party coverage or redistribute restricted fields | Read the portal, guide, licence and archive history. Record distinctions in SOURCES. |
| Snapshot | Overwrite data or expose a signed URL | Exclusive UTC filenames, immediate provenance, no signed links in logs |
| Database | Wrong column names, mixed offsets, duplicate IDs | Compare actual header, parse offsets, test malformed rows, count unique IDs and replay |
| Monitoring | Accept a partial or stale feed | Test both sides of the count threshold, reject future and stale labels, compare latest successful runs |
| Scheduling | Machine offline or permissions lapse | Daily local task and weekly review of successful times. First unattended run blocked by HTTP 403. Both scheduled checks now use the independent archive. |
