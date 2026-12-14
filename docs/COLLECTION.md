# Private station collection

I keep the raw CSVs, Parquet files and DuckDB database private. They contain individual station records and can include contact details. See [terms and provenance](SOURCES.md) and [storage decisions](DECISIONS.md).

## Collect and check

With the [project environment](../README.md) active, the local schedule runs `python -m rf.daily` from the repository root at 17:15 and 20:15 UK time. Keep the machine awake and the scheduler available. Run only one collector at a time. The official API is primary. Each run also verifies the independent archive as a private fallback and compares station IDs when both feeds succeed. The archive is never merged with the official series.

The evening check verifies an existing UK-day receipt or retries a missing capture. Hashes bind each receipt in `data/processed/api-days` to the downloaded batches, source log and summary. A changed file requires investigation. Preserve the originals. Check the newest successful receipt, the API source log and the archive retrieval time before retrying. Incomplete attempts remain separate. A failed check returns a nonzero exit even if one feed succeeded.

Count up to 14 consecutive verified UK calendar days of scheduled official captures. A successful recovery can complete that day. The pilot, archive-only days and duplicates cannot increase the count. A missed day resets it. Inspect the history for gaps and ensure submissions advance before relying on continuity. This is a collection check only. Station sample eligibility and any analysis remain separate decisions.

## Historical browser route (inactive)

For this route only, install Chrome and [Node.js 24.22.3](https://nodejs.org/dist/v24.22.3/) and run `npm ci --ignore-scripts`. This installs [Playwright 1.62.1](https://registry.npmjs.org/playwright/1.62.1) from the lock file. The browser uses the public button without an account.

- Windows PowerShell — run `./scripts/collect.ps1`. The script uses Node on PATH or the extracted official Windows x64 distribution under `.venv-cache/node-v24.22.3-win-x64`.
- Other platforms — activate the environment and run `python -m rf.collector` from the repository root with Node on PATH.

The browser clicks the public link and passes the displayed update time and bytes to Python. The portal shows minute precision. Its label can precede individual timestamps by seconds. Retrieval time identifies a capture. Repeated captures of one publication are not independent price observations. Run one collector at a time. Check the log in docs/SOURCES.md and compare hashes before use.

Query data/processed/stations.duckdb with DuckDB.

```sql
SET TimeZone = 'UTC';
SELECT retrieved_utc, published_utc, count(*) AS stations,
       count(DISTINCT "forecourts.node_id") AS distinct_ids, min(source_sha256) AS hash
FROM snapshots GROUP BY retrieved_utc, published_utc ORDER BY retrieved_utc DESC;
```

## Recovery

On 12 December 2026 both the [public access link](https://www.gov.uk/guidance/access-the-latest-fuel-prices-and-forecourt-data-via-api-or-email) and its destination on the developer portal returned HTTP 403 when fetching the CSV access page. The GOV.UK guidance page itself worked. The response gave no cause. Check the [service support page](https://www.gov.uk/guidance/fuel-finder/help-and-support) if failures persist. The runner reports only the HTTP status or stage, never signed URLs. A repeated or older publication label or unchanged file hash fails before a new raw file is written. If the portal fails or repeats a release, the runner tries the [independent archive](https://github.com/matthewgall/fuelfinder-archive). A schema or record validation error on an official file still stops collection. BACKUP ONLY means the official capture is missing. The archive-only command remains available for separate recovery.

The backup CSV is in data/raw/fallback and compressed Parquet in data/processed/fallback. Both are private. The filename records the exact archive commit. The collector checks the Git blob, schema, recency of actual price submissions, unique station counts and SHA-256 provenance. It never writes backup records into the official database. Validate a saved copy with rf.fallback.read_backup(path) using its Parquet path. Compare its source_sha256 to an official snapshot hash before considering it reconciled. A matching file is redundant and should not be counted twice. If a match is unavailable, keep the backup separate and report the gap. A station submission, a Git commit and an official publication are distinct events.

If validation fails, inspect the error against the official page and the saved header. Preserve the raw file and log. Never lower a threshold to force a pass. Recheck the source, availability and station composition. For a verified official file only, call `rf.collector.index_snapshot(path, publication_datetime)` with the logged UTC publication time. Replay in retrieval order into a fresh processed directory to rebuild. Replaying the same capture does not append it twice. Times on the first log entry are UK winter time (UTC). Keep a private backup. A missing collection day cannot be inferred from the next snapshot.

## Acceptance checks

| Task | Risk | Verification |
|---|---|---|
| Terms and history | Mislabel third-party coverage or redistribute restricted fields | Read the portal, guide, licence and archive history. Record distinctions in SOURCES. |
| Snapshot | Overwrite data or expose a signed URL | Exclusive UTC filenames, immediate provenance, no signed links in logs |
| Database | Wrong column names, mixed offsets, duplicate IDs | Compare actual header, parse offsets, test malformed rows, count unique IDs and replay |
| Monitoring | Accept a partial or stale feed | Test both sides of the count threshold, reject future and stale labels, compare latest successful runs |
| Scheduling | Machine offline or permissions lapse | Daily local task and weekly review of successful times. First unattended run blocked by HTTP 403. Both scheduled checks now use the API first and check the archive separately. |

## Official API and manual pilot

The schedule uses the read-only endpoints. See the official [token specification](https://www.developer.fuel-finder.service.gov.uk/fuel-finder/apis-ifr/access-token/docs?operationId=generateAccessToken) and [information recipient endpoints](https://www.developer.fuel-finder.service.gov.uk/fuel-finder/apis-ifr/info-recipent/docs?operationId=getAllPFSFuelPrices).

For an authorised manual capture, use a private .env following .env.example and retain a verified official CSV baseline. From the activated environment run `python -m rf.fuel_api`. One in-memory token serves both paginated feeds. Run one client at a time. Avoid repeated launches while a token is valid. Keep all credentials, responses and private logs out of version control.

Each attempt gets a separate UTC directory under data/raw/api-pilot. Check sources.md there for per-batch retrieval times and digests. An interrupted capture may leave partial files. Require download.json and review the matched counts, closures and timestamp coverage before use. A later 404 terminates a paginated feed. Without an independent total, a truncated feed could still pass a count threshold. Batches can change during retrieval. Never interpret the start time as a common publication time.

Keep the two price timestamps distinct. Standard diesel uses B7_STANDARD in the API and B7S in the CSV. Missing prices remain missing. The API collector does not update DuckDB or establish a continuous official series. Check 14 consecutive clean official days before relying on continuity.
