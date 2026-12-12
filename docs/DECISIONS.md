# Decisions

I use this log to explain what I chose, why I chose it and which alternatives I considered. I record later changes separately so readers can see what I decided before seeing the results.

## Pre-registration

Status: draft for review. [Detailed protocol](ANALYSIS_PLAN.md) forms part of this proposal. No tag exists.

Exploratory diagnostics precede registration. Freeze the reviewed design and tag it before confirmatory estimation.

```
git tag prereg-v1
git push origin prereg-v1
```

Any change after the tag is recorded under Amendments, with the date and the reason.

### Phase 2: national asymmetric error correction model

| Item | Choice | Reason |
|---|---|---|
| Sample: dates, fuels | 26 Jun 2006–7 Dec 2026, ULSP and ULSD | Common full weeks for both refined benchmarks |
| Primary cost measure | EIA New York Harbor gasoline and ULSD, plus Brent | Closer to the supply chain but a geographic proxy |
| Alignment of daily costs to weekly prices (see D1) | D1 trailing seven days through the source label | Smooth one-day noise and avoid assigning future quotes |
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
| Primary competition measure and radius | Independent rivals within three great-circle miles | Middle of the proposed radius range |
| Standard errors: cluster level, or Conley distance cutoff | Two-way clusters by local authority and day | Allow shared local and common daily shocks |
| Multiple-testing correction: method and family of tests | Holm 5% across fuels, measures and mechanism contrasts | Limit false positives across related tests |
| Minimum detectable effect and power calculation | Simulate 80% power for a 1p gap per 10p shock, minimum 20 days per sign | Variation is shared across stations |
| Price cleaning rules | Daily median bounds and one-day reversals per protocol, report raw sensitivity | Separate reporting errors from real extremes |
| Endogeneity controls | Station and day effects, local comparisons, rurality, motorway, English deprivation | Reduce observed sorting bias without claiming identification |

### Amendments

| Date | Change | Reason |
|---|---|---|

## Decision log

| ID | Date | Decision | Why | Alternatives considered | Status |
|---|---|---|---|---|---|
| D1 | 2026-12-12 | Propose the trailing seven-day mean through the printed date. | Reduce one-day noise and avoid shifting past the source label. | Single reference day and the calendar variants in the protocol. | Proposed |
| D2 | 2026-12-12 | Keep raw and processed data private, local and ignored by Git. Publish only code, provenance and reviewed aggregates. | Phone fields and possible third-party rights need care. | Release assets or a data branch expose records and complicate removal. | Approved |
| D3 | 2026-12-12 | Fail on a fall greater than 10% from the previous accepted station count or a portal label older than 36 hours. Reject future labels and backwards publication times. | Operational defaults chosen for this collector. A tenth of the network warrants investigation. A day plus half a day allows for irregular spacing of two daily updates. | A fixed station minimum would age poorly. Compare IDs separately before analysis. | Monitor |
| D4 | 2026-12-12 | Run locally daily at 17:15 UK using the public CSV button. Check again at 20:15 UK after the 12 December HTTP 403. Skip a repeat download if the evening capture is verified. | The runner reached the source and local storage persists between runs. The first portal label observed was 16:00 the preceding day. | Hosted Actions would need separate private storage and a runner access check. | First unattended request refused, retry scheduled |
| D5 | 2026-12-12 | Use daily EIA Europe Brent Spot FOB RBRTE as the crude comparison. | Public daily history with no futures expiry or roll rule. | ICE futures would add maturity and roll choices. Refined products remain core. | Chosen |
| D6 | 2026-12-12 | Descriptive costs carry each quote forward separately and convert each calendar day before averaging. Cap ages at 8 days for oil and products and 4 for FX. | Observed maximum gaps of 9 and 5 calendar days respectively. New longer gaps require review. | Interpolation leaks future prices. Compare stricter freshness filters before inference. | Descriptive only |
| D7 | 2026-12-12 | Apply taxes on published dates. Keep modelled next working day separate. | All published duty and VAT fields agree. Moving 31 Aug 2009 to 1 Sep changes duty and moving 3 Jan 2011 to 4 Jan changes VAT. | Test published dates versus holiday shifts and omission of ambiguous weeks before registration. | Proposed |
| D8 | 2026-12-12 | I keep a private backup from matthewgall/fuelfinder-archive when official access fails. | Match Git blob, require recent commit and submission activity under D3, check station counts and store separately. | Official-only collection loses coverage during outages. Never infer publication from a commit. | Approved for backup only |
