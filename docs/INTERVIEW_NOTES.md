# Interview notes

## Can I trace a number back to its source?

I keep the file as downloaded and record its public link, retrieval time, licence and SHA-256 fingerprint. That lets me distinguish two editions of the same file. A link alone would take me to the latest edition.

## What is one observation?

In the station database it is one forecourt in one retrieval. The public file contains a station identifier, several grades and their own price timestamps. I keep the publication and retrieval times separate. Two downloads of the same release would give me two captures but no extra evidence of price adjustment.

## Why use the CSV?

I can verify the public CSV without an account. It gives me snapshots, so I cannot claim to observe the sequence of changes between releases. An authenticated incremental feed might help with timing. I would first check its event coverage and retention.

## How do I know the collector worked?

I compare the live header with the one I tested, check for missing and duplicate IDs, compare counts and inspect update times. DuckDB lets me check the panel in SQL and compressed Parquet keeps a separate copy of each processed snapshot. A stable station count alone cannot rule out stations entering or leaving.

## Questions awaiting evidence

The ECM, the 2022 exclusion, competition and location choice, zonal pricing, implications for the CMA and improvements with better data all need actual results. No confirmatory model has been run.

## What did I check before comparing prices?

I preserved the date printed in each DESNZ row and used a separate Monday key to count weeks. I found 1,227 weeks from 9 June 2003 to 7 December 2026, with no duplicates or gaps. The labels on 26 August 2003, 4 May and 31 August 2004, 18 April 2006 and 10 April 2007 are Tuesdays. The label on 28 August 2013 is a Wednesday. Forcing Monday dates could attach the wrong costs. For Brent, I keep blank daily cells in their weekday positions so a missing Tuesday cannot move Wednesday's price back a day.

The EIA file contains 9,147 daily quotations from 20 May 1987 to 8 December 2026. The exchange-rate download contains 6,072 observations from 2 December 2002 to 10 December 2026. Counts describe the archived inputs, before aligning the samples.
