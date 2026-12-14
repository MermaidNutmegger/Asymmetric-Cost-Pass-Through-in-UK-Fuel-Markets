# Decisions

I use this log to explain what I chose, why I chose it and which alternatives I considered. I record later changes separately so readers can see what I decided before seeing the results.

## Pre-registration

Status: draft for review. [Detailed protocol](ANALYSIS_PLAN.md) forms part of this proposal. No tag exists.

Exploratory diagnostics precede registration. Freeze the reviewed design and tag it before confirmatory estimation.

```
git tag -a prereg-v1 -m "Freeze the reviewed research protocol and source manifest"
git push origin prereg-v1
```

After verifying the tag on GitHub, create a release for that exact tag with the protocol, limitations and input manifest. Exclude private data. Any change after the tag is recorded under Amendments, with the date and the reason.

### Phase 2: national asymmetric error correction model

| Item | Choice | Reason |
|---|---|---|
| Sample: dates, fuels | 26 Jun 2006–7 Dec 2026, ULSP and ULSD | Common full weeks for both refined benchmarks |
| Primary cost measure | EIA New York Harbor gasoline and ULSD, plus Brent | Closer to the supply chain but a geographic proxy |
| Alignment of daily costs to weekly prices (see D1) | D1 revised in D9 and D15, seven calendar days ending before the inferred survey | Smooth one-day noise and avoid assigning future quotes |
| Long-run relation | Gregory–Hansen C with a single intercept shift, C/S and stable comparators | D10, D11, D16 and the protocol specify eligibility and uncertainty |
| ECT sign convention: which residual sign means price above equilibrium | Price minus fitted, positive above equilibrium, lag both signed parts once | Preserve direction and expect both adjustment speeds negative |
| Lag selection: criterion and maximum lag | BIC on common rows, q=0–8 including impact and r=1–8 | Parsimonious dynamics through the final chart horizon |
| Standard errors: Newey–West bandwidth rule | Bartlett HAC, eight lags | Cover dependence over the headline horizon |
| Primary Wald hypothesis (one of H1–H3 below) | H1 jointly by fuel, Holm over the two refined tests | Detect different short-run paths even if sums coincide |
| Secondary hypotheses | H2 and H3, plus crude H1–H3 | Separate cumulative effects and equilibrium correction |
| Bootstrap: block or sieve, block length rule, replications | Recursive moving blocks, ceil(T^(1/3)), 1,999 draws, seed 20261212 | Retain dependence and repeat both stages |
| Outlier rules | Flag input conflicts and stop on invalid records. Keep genuine extremes | Avoid deleting supply shocks |
| Robustness checks, listed in advance | All variants and duty counterfactual in the detailed protocol | Avoid specification selection after seeing estimates |

Wald hypotheses:

- H1, short-run symmetry lag by lag: β⁺ᵢ = β⁻ᵢ for every i (joint test).
- H2, cumulative short-run symmetry: Σᵢ β⁺ᵢ = Σᵢ β⁻ᵢ.
- H3, symmetric adjustment to equilibrium: θ⁺ = θ⁻.

### Phase 3: station-level analysis

| Item | Choice | Reason |
|---|---|---|
| Zonal or centralised pricing test, and how the analysis changes if found | Distant same-brand match screen then zones, exclude candidates and repeat with them | Separate common pricing from independent local responses |
| Primary competition measure and radius | Verified distinct groups and brands within three great-circle miles | Middle of the proposed radius range |
| Standard errors: cluster level, or Conley distance cutoff | Two-way clusters by local authority and day | Allow shared local and common daily shocks |
| Multiple-testing correction: method and family of tests | Holm 5% across fuels, measures and mechanism contrasts | Limit false positives across related tests |
| Minimum detectable effect and power calculation | Simulate 80% power for a 1p gap after 14 days per 10p shock, minimum 20 days per sign | Variation is shared across stations |
| Price cleaning rules | No age limit, closure checks, daily median bounds and one-day reversals, report raw sensitivity | Separate reporting errors from real extremes |
| Endogeneity controls | Station and day effects, local comparisons, rurality, motorway, English deprivation | Reduce observed sorting bias without claiming identification |

### Amendments

| Date | Change | Reason |
|---|---|---|

## Decision log

| ID | Date | Decision | Why | Alternatives considered | Status |
|---|---|---|---|---|---|
| D1 | 2026-12-12 | Propose the trailing seven-day mean through the printed date. | Reduce one-day noise and avoid shifting past the source label. | Single reference day and the calendar variants in the protocol. | Original proposal, superseded by D9 |
| D2 | 2026-12-12 | Keep raw and processed data private, local and ignored by Git. Publish only code, provenance and reviewed aggregates. | Phone fields and possible third-party rights need care. | Release assets or a data branch expose records and complicate removal. | Approved |
| D3 | 2026-12-12 | Fail on a fall greater than 10% from the previous accepted station count or a portal label older than 36 hours. Reject future labels and backwards publication times. | Operational defaults chosen for this collector. A tenth of the network warrants investigation. A day plus half a day allows for irregular spacing of two daily updates. | A fixed station minimum would age poorly. Compare IDs separately before analysis. | Monitor |
| D4 | 2026-12-12 | Run locally daily at 17:15 UK using the public CSV button. Check again at 20:15 UK after the 12 December HTTP 403. Skip a repeat download if the evening capture is verified. | The runner reached the source and local storage persists between runs. The first portal label observed was 16:00 the preceding day. | Hosted Actions would need separate private storage and a runner access check. | Suspended, see D13 |
| D5 | 2026-12-12 | Use daily EIA Europe Brent Spot FOB RBRTE as the crude comparison. | Public daily history with no futures expiry or roll rule. | ICE futures would add maturity and roll choices. Refined products remain core. | Chosen |
| D6 | 2026-12-12 | Descriptive costs carry each quote forward separately and convert each calendar day before averaging. Cap ages at 8 days for oil and products and 4 for FX. | Observed maximum gaps of 9 and 5 calendar days respectively. New longer gaps require review. | Interpolation leaks future prices. Compare stricter freshness filters before inference. | Descriptive only |
| D7 | 2026-12-12 | Apply taxes on published dates. Keep modelled next working day separate. | All published duty and VAT fields agree. Moving 31 Aug 2009 to 1 Sep changes duty and moving 3 Jan 2011 to 4 Jan changes VAT. | Test published dates versus holiday shifts and omission of ambiguous weeks before registration. | Original proposal, superseded by D9 |
| D8 | 2026-12-12 | I keep a private backup from matthewgall/fuelfinder-archive when official access fails. | Match Git blob, require recent commit and submission activity under D3, check station counts and store separately. | Official-only collection loses coverage during outages. Never infer publication from a commit. | Backup approved, see D12 for audit |
| D9 | 2026-12-12 | Revise D1 and D7 after review. End the seven-day cost mean before the inferred survey morning, tax on that morning and retain both printed-date alternatives. | DESNZ workbook Methodology A5 describes the next working morning. Including that day's US quote risks looking ahead. Historical consistency remains uncertain. | Preserve original descriptive series. Compare the last quote and five equally weighted common trading dates. | Proposed |
| D10 | 2026-12-12 | After seeing the residual sign imbalance and the review, propose C for every pair, C/S and stable comparators, and both signs in each regime per protocol. | A single intercept can confound date with equilibrium position. Deflate both series as a sensitivity. | Separate regime slopes, stable relation and split samples. Never choose by significance. | Proposed after exploratory scans |
| D11 | 2026-12-12 | Record conflicting tests. Printed gasoline level ADF p≈0.029 and KPSS p≤0.01 reject opposite nulls. I reproduced petrol–Brent Phillips–Ouliaris Zt p≈0.031 with arch 9.0.0 against printed Engle–Granger p≈0.100. D9 gives Engle–Granger p≈0.012. Both D9 and D15 give Phillips–Ouliaris p≈0.037. | A change of timing changes the conclusion. D9 was motivated by the survey. Gasoline remains mixed. | Apply integration checks before the break test. Retain unavailable slots for Holm only. | Exploratory, see rf.groundwork and rf.breaks |
| D12 | 2026-12-12 | Audit a frozen historical copy privately. Propose a separate historical sample and future official replication under [station rules](STATION_PLAN.md). | Capture the rise while distinguishing archive dates from publication. Test age limits and verify operator links. | Keep historical files for audit only and wait for prospective coverage. | Audit approved, sample undecided |
| D13 | 2026-12-12 | Suspend scheduled portal requests after HTTP 403. Use only private archive checks at both existing times until the email route is ready. | Preserve partial coverage without relying on blocked access. | Official API requires separate setup. Check 14 clean official days after switching. | Superseded by D23 |
| D14 | 2026-12-12 | Narrow D2 for the two DESNZ OGL CSVs under fixtures/desnz. Keep FX, EIA and station files private. | The nominal peaks can be checked offline. EIA page scripts vary, so verify parsed values separately if raw hashes differ. | Hash-only recovery depends on historical availability. | Approved for these CSVs only |
| D15 | 2026-12-12 | Refine D9 after inspecting the 2009 and 2011 tax boundaries. Use the printed date for both taxes and the cutoff if rolling forward changes a tax rate. | The published rates support the label in both cases. Applying later rates risks spurious dips. | Roll all holidays or drop both weeks. Survey history still uncertain. | Proposed |
| D16 | 2026-12-12 | Maintain I(1) conditionally for both fuels and compare the old strict screen. Retain the difference and break requirements. | After seeing level ADF p-values near 0.028, 0.051 and 0.054 I reconsidered letting one cutoff determine eligibility. The data do not establish the assumption. | The old screen withholds refined petrol. Preserve both primary slots and report test disagreements. | Proposed after diagnostics |
| D17 | 2026-12-12 | Withdraw the 14-day exclusion after reviewing CMA evidence and cut losses. Keep stationary quotes, report age sensitivities and exclude flagged closures. | Fuel Finder does not accept repeat submissions at the same price. Age selection can remove the cuts being studied. | Also show results excluding sites with no observed changes. | Proposed |
| D18 | 2026-12-12 | Use 14 days for the main station contrast, with 7 and 21 days for comparison. | The CMA used a two-week purchasing proxy. Its December report already examined competition and feathering during conflict periods. | Compare an independent longer calendar and explicitly report sensitivity to the horizon. | Proposed |
| D19 | 2026-12-12 | Evaluate A₈ as the primary national measure and compare dynamic, static and imposed unit-slope approaches using simulated retail outcomes. | Exploratory simulations exposed false rejections and sensitivity to slope estimation. H1 alone cannot establish direction. | Preserve H1–H3 with separate restricted tests and compare week-four responses. | Synthetic validation agreed, empirical design pending |
| D20 | 2026-12-12 | Use ±4 pence-weeks per litre as a secondary equivalence margin for the paired ±10p experiment. | A research judgement about practical magnitude. A non-rejection alone does not show equivalence. | Omit equivalence claims if calibration fails. | Margin agreed |
| D21 | 2026-12-12 | Commit a digest of the private final seed before screening. Use separate streams and a fixed stopping rule in the [validation design](VALIDATION.md). | Protect the final evaluation from selective repetition. | Leave unsupported outcomes indicative. | No selection or final simulation run yet |
| D22 | 2026-12-12 | Audit possible unit errors in the private station archive before deciding whether to convert any values. | A plausible value after multiplication by 100 is insufficient evidence of original intent. | Keep original text, flag candidates and compare exclusions with conversions in a future sensitivity. | Counts only, no price changes |
| D23 | 2026-12-13 | Use the official read-only API first at the existing daily check and recovery times. Keep the archive separate for comparison and fallback. | A live pilot verified access, coverage and timestamps. Require 14 consecutive clean official days before relying on continuity. | Archive-only checks under D13 or a future email subscription. | Approved, continuity pending |
