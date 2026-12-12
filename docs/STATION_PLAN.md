# Proposed station design

Part of the [draft protocol](ANALYSIS_PLAN.md). The historical copy is authorised for a private audit only. Its role below is a proposal for a separate decision before registration.

## Sources and dates

I propose the independent archive's consistent 68-column period from 26 February to 12 December 2026 as the historical sample, ending estimation at common cost coverage. A purely prospective sample misses the earlier rise. Compare with an extended archive-only series after checking the 69-column crosswalk for IDs, prices, units and timestamps row by row on overlapping dates. Exclude the earliest 57-column files from timed analysis. If the historical sample is declined or fails validation, retain it for audit only and put the prospective design back for review.

Freeze the archive revision, source digest list and schema definitions. Compare every available official overlap byte for byte. Investigate mismatches against nearby revisions and station counts before use. Unexplained conflicts in comparable releases suspend inclusion. Two matches cannot establish authenticity throughout. Never backfill the official series with third-party files.

Choose the last verified revision per London civil day using commit time solely for capture order and day assignment. Break ties by repository history. Compare first versus last capture. For official replication use the last verified publication per day for 365 calendar days starting with the first successful official collection after 12 December 2026. Assess coverage and power at 90 days without testing the hypotheses. Report missing days, first and last appearances, re-entry and composition by area, type and fuel. Compare all eligible sites with a balanced panel. Disappearance alone cannot establish closure.

## Quality and geography

Require a known schema, intact hashes, usable IDs, correct units and timestamps. Collapse only byte-equivalent field duplicates in the historical audit, report counts, and quarantine conflicting site-day duplicates within a snapshot. Investigate network losses over 10% and missing regions. Reject missing or future effective times for priced rows. Use the UTC timestamp of the chosen revision or official publication as the observation cutoff. Retain valid unchanged prices regardless of age, including sites with no observed change. Exclude observations marked temporarily or permanently closed. Blank flags mean unknown. Repeat excluding incomplete flags and separately excluding sites with no changes. The [CMA](SOURCES.md) explains why identical prices cannot be resubmitted. An old effective timestamp measures time since change. Requiring recent changes can remove slow responses disproportionately in rural areas. Compare 7, 14 and 30 elapsed day limits at both endpoints and report lost cuts by fuel, date and rivalry when available.

Reject non-positive or unparseable prices. Flag positive observations outside 0.5–1.5 times the daily fuel median and jumps of at least 10p that reverse to within 1p of the starting price the following day. Drop flags in the main series. Show counts and include flagged prices in sensitivity checks. Never fill gaps or calculate changes over missing days.

Use the contemporaneous [ONS Postcode Directory](SOURCES.md) for country and local authority after uppercasing postcodes and removing spaces. Keep unmatched cases explicit. Validate coordinates against postcode geography. Apply English deprivation ranks only to England. Compare price levels and dispersion within authorities controlling for rurality, motorway status and station type. Report coverage lost to each linkage.

Keep a private raw-to-clean brand table using Unicode normalisation, whitespace collapse and case folding. Preserve missingness and do not fuzzy-match. Establish the pricing operator using dated trader records and verify legal entities and group links against Companies House records. Record evidence dates, franchise uncertainty and changes. Shared branding alone cannot establish common control. Report the share of eligible focal stations with a verified operator and complete neighbour classifications within three miles. If that share falls below 80% in either fuel, withhold the operator-based comparison for that fuel. This proposed threshold limits exclusions to one fifth. Report the count of distinct other physical sites irrespective of branding as a descriptive fallback. Preserve unavailable testing slots. Never recast the fallback as verified rivalry.

## Local rivalry and pricing groups

Use distinct sites and great-circle distances. Freeze local exposure at first eligible observation. Primary rivals have verified distinct operators, separate group control and different known brands within three miles. Exclude unresolved focal operators. Report unknown neighbours and sensitivity excluding any affected catchment. Also allow independently verified same-brand dealers and compare counts assuming all unresolved neighbours compete. Repeat at one and five miles. The fourth exposure is distance to the nearest rival supermarket, signed so that higher means closer. Report the supermarket definition and site list evidence before coding.

Compare each group's same-brand pairs over 50 miles apart with cross-brand pairs matched by day and distance band (10 miles). Flag centralisation when at least 80% of nonzero change events match exactly in size and day over at least 20 events and exceed controls by 20 percentage points. Check 70% and 90%. Screen contiguous same-group clusters within three miles by the same event rule for zones. Exclude flagged groups or zones from the primary speed comparison, repeat with all sites and report groups without enough events. Synchrony cannot establish who set a price.

## Estimation and power gates

For each fuel and exposure C scaled by its interquartile range, estimate on consecutive days only

\[
\Delta p_{it}=a_i+d_t+\sum_{k=0}^{13} C_i(b_k^+\Delta c^+_{t-k}+b_k^-\Delta c^-_{t-k})+e_{it}.
\]

Use the prior calendar day's latest available refined quote and FX, with D6 limits, converted to pence per litre. Use signed changes as in the national model. Day effects absorb common cost movements. The high-minus-low difference in 14-day rise versus fall magnitudes per 10p is ten times the sum of the coefficient differences. The primary contrast sums lags 0–13. Report the first seven days from the same model, and a separate 0–20 fit for the 21-day response. Compare all three on the longer common sample. The 7- and 21-day contrasts are descriptive. A two-week procurement proxy motivates a longer window but cannot determine the true response horizon. If the interquartile range is zero, mark the comparison unavailable. Cluster by local authority and date, and compare region-by-day effects. Spatial dependence can cross borders. Location, demand and selection into reporting may explain a gradient.

One 5% Holm family contains 14 slots, seven per fuel. Four test the gradient above. Three address mechanisms using the three-mile measure.

- Search predicts a smaller rise–fall gap with more rivals after launch. A launch interaction requires comparable pre-launch observations, absent here.
- Compare supermarket and other sites' shares of first cuts within three miles over seven days following a daily cost fall. Split ties equally and compare with their shares of eligible sites. Use non-overlapping windows, starting at the first qualifying fall. Leadership need not imply coordination.
- Test the change in the gradient with verified throughput using a triple interaction and lower-order terms. Inventory turnover may change pass-through. Amenities alone are weak proxies.

Retain unavailable tests as 1 for adjustment only. Publish the reason. No hourly claims.

The preliminary calculation in rf.design_power uses actual changes on the archive calendar and Gaussian daily high-minus-low noise with 1p marginal standard deviation and autocorrelation 0 or 0.5. It uses the strictest Holm threshold. Show how the detection threshold scales with noise at each horizon. As a calibration check, rf.quote_audit uses a fixed hash of station ID and seed 20261212 to split sites into two arbitrary groups. Compute the sample standard deviation of daily differences between group mean price changes on adjacent dates. Random groups can average away local dependence. This check cannot establish power for geographic contrasts.

After registration and approval, require at least 20 distinct shock days of each sign. Fit the symmetry-restricted panel for calibration, preserve missingness and resample complete daily residual vectors in overlapping 21-day blocks to retain shared shocks and serial dependence. Use 1,999 draws with seed 20261212. Inject the contrast uniformly across 14 lags and bisect to find 80% rejection at 0.05/14. If the detectable gap exceeds 1p per 10p shock, or variation is inadequate, prioritise levels and national analysis. An imprecise result cannot establish symmetry.
