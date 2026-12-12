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

## Why strip VAT first?

VAT applies to the price including duty. Dividing the pump price by one plus the VAT rate gives a price that still includes duty. Subtracting duty then isolates the pre-tax component. I checked the dated schedules against both fuel columns on every published date.

## What does the chart tell me?

The consumer price less taxes and crude is a combined spread. It can reflect refining, shipping, distribution, inventories and retailing. It cannot measure retail profits or tell me whether increases reach drivers faster. I computed daily sterling costs before averaging because the exchange rate and the oil price both change during a week.

## Why do the groundwork?

A levels regression can look convincing even if two series just drift. ADF starts from a unit root and KPSS from stationarity. If the evidence supports differences that are stable but levels that drift together, I then test whether the gap from the fitted relationship is stable. I use cointegration critical values because the fitted gap was estimated from these observations. If the evidence fails, I cannot defend a speed of return to an equilibrium.

## What does the sign mean?

I subtract the fitted price from the actual price. A positive lagged error means the retail price was high relative to the model. A negative adjustment coefficient then pushes predicted price changes down. A negative error multiplied by a negative adjustment coefficient pushes them up. These are model implications to test, not assumptions about the findings.

## Why an error correction model?

A levels regression gives one long-run association. I also want to know how much changes immediately, how much follows later and whether a previous gap closes. A lasting shift in the usual gap could make early years look cheap and later years expensive. I therefore compare a level shift with an unchanged relationship and a changing slope. The review prompted this change. I recorded the conflicting tests in D11.

## Could 2022 drive the answer?

I cannot rule that out yet. Both refined level-shift diagnostics select dates before 2022. Those dates say nothing by themselves about response speeds. I would repeat the analysis excluding 2022, discard lags crossing the gap and compare the earlier and later samples.

## Why might rivalry and prices move together?

Busy sites can attract entry and turn over stock quickly. Two sites with the same sign can set prices independently, and distant sites may follow one central rule. I need evidence about operators, timing and location before interpreting a local pattern. Even then the comparison is observational.

## What would I tell the CMA?

I can document prices and check the timing of benchmarks. I cannot yet conclude that retailers pass on falls slowly. My additional question is whether any delay varies with nearby rivalry. Contract terms, dates of deliveries and actual acquisition costs would make that comparison more credible.

## What would better data change?

With verified publication histories I could distinguish a report that went stale from a price that genuinely stayed fixed. With volumes and delivery dates I could test inventory explanations directly. Archived snapshots cannot show every price between captures.

## Has the CMA already tested this question?

Yes. Paragraph 5.56 of its December 2026 report found no link between weaker local competition and feathering during the conflict periods studied. I want to test how well that finding carries over to a broader calendar, with separate fuels and several response horizons. Higher prices in an area can coexist with similar adjustment speeds.

## Why keep an old price?

Fuel Finder prevents a retailer from submitting an identical price again. A station that waits three weeks before cutting is precisely a case I need to observe. Removing its earlier quote would erase the cut when I calculate the daily change. I can check the sensitivity to different age limits and investigate closure flags separately.

## Why challenge the estimator before using it?

With simulated retail prices I know the true response. I can check whether an estimated slope leaves a misleading pattern in the errors even when increases and decreases are passed through equally. I vary the cost path, adjustment speed and structural changes, then measure false alarms as well as sensitivity. Software tests alone cannot establish statistical reliability.

## Why sum the gaps over eight weeks?

Two retailers could both finish adjusting by week eight but differ in how long consumers wait for a cut. I compare separate 10p rises and falls and sum the signed weekly gaps. A positive total means a larger upward response in aggregate. A zero total could hide early and late differences that cancel. The total is measured in pence-weeks per litre. A real household bill would also depend on purchases and actual shock timing.

## Why are the cost benchmarks different?

The refined benchmark includes refining margins. Brent is crude, so variation in refining margins remains in the price-minus-Brent spread. Neither series reveals the price paid by a British forecourt. In the level diagnostics the ADF probability around 0.051 refers to New York Harbor ULSD. The corresponding UK pre-tax retail diesel figure is around 0.50.
