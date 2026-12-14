# National qualification engineering notes

13 December 2026 · Synthetic development only · [Validation design](VALIDATION.md) · [Candidate settings](../config/validation.toml)

## What I would take forward

Keep refined A₈ as the question under review. Evaluate the secondary equivalence decision separately. Keep the original zero split as the reference and compare an overlap-constrained threshold as a sensitivity. Include the adaptive and fixed-dimension H1 comparison in a separate validation design. These are proposals. No candidate has passed statistical qualification.

**The most important limitation is now visible in a controlled example.** Even when retail pricing is symmetric, a proxy which records rises and cuts differently can make the estimated response look asymmetric in either direction. The error concerns what is measured. Increasing the number of bootstrap draws cannot recover the unobserved target.

## A market with two observable benchmarks

[lab.economy](../src/rf/validation/lab.py) generates a common random-walk crude price B, two fuel-specific wholesale costs W and two retail series P. The starting point is a positive level in pence per litre. For fuel j, W equals B plus a fixed margin and, where enabled, a stationary AR(1) wedge with persistence 0.85 and marginal SD 1.5p. The refined observation is either W, W plus a separate AR(1) error, W delayed by a week, or W with a sign-dependent temporary discrepancy. The common crude path omits the wedge. One history of P per fuel is used in every fit. The counterfactual benchmark changes leave the retail innovations unchanged.

- In the exact control both observed paths differ from W by constants at most. In the constant-slope designs a free intercept absorbs that difference. The signed cost changes are identical, so the restrictions and A₈ have known truth. This control is deliberately redundant and cannot establish reliability with two distinct noisy proxies.
- In the refined-exact control the refined nulls are known. The Brent restrictions generally have unknown truth. With two noisy proxies, an oracle using W provides a diagnostic comparison. Calling every departure from the latent answer a size distortion for the proxy regression would conflate two targets.
- If e is the true change in W, the delayed-cut measurement is W − 0.6 min(e,0). The delayed-rise variant uses max instead. The error lasts one week, so observed changes contain the reversal of the previous error. This is a stress construction. No claim is made about the size or direction of UK measurement error.
- The noise options add AR(1) persistence 0.45, triple the innovation scale in the middle third with RMS normalisation, or combine them. A separate unrelated random walk supplies a no-cointegration control. In that case record a false eligibility decision if the gate passes. An A₈ target for that walk is undefined.

### A check by hand

Start from equilibrium with no lagged changes. In calibration A the contemporaneous coefficient is 0.30 × 0.45 = 0.135. True ±10p changes then give retail changes of ±1.35p in the absence of noise. If the proxy records the entire rise but only 4p of the cut on impact, a calculation using the two observed denominators gives 1.35/10 = 0.135 and 1.35/4 = 0.3375. The measured rise-minus-cut difference is −0.2025. Delaying the rise instead gives +0.2025. This two-observation arithmetic isolates the denominator effect. It gives no formula for bias in an estimated eight-week model, which also observes the catch-up and re-estimates the equilibrium error.

An additional diagnostic is to sum response gaps across two reflected markets with both retail and cost changes reversed. In a sign-equivariant estimator the reflected signed responses exchange places and reverse signs. The two estimated areas then cancel even if each has large error. A near-zero pooled mean bias can therefore hide large conditional errors. For mirrored designs report each direction separately. Never use a pair of mechanically reflected paths as two independent Monte Carlo samples.

For a known true-null set T and an unknown set U, let R be the rejected slots after Holm adjustment over **all** planned slots. For each synthetic history the false-rejection indicator lies between

    1{R intersects T}  and  1{R intersects (T union U)}.

The bounds follow from set inclusion. Both are observable. They refer to rejection events, not the magnitudes of the proxy coefficients. With numerical losses, retain the failure flag and withhold a qualification decision. Narrow bounds would be informative. Wide bounds would show what is unidentified. Averages across replicates would still need Monte Carlo uncertainty. No unknown null is silently assigned a convenient value.

## Small engineering observations

These were deliberately bounded checks conducted during development. I had seen the earlier overlap failures when I designed the constrained search. None of these paths is eligible as fresh validation evidence. These observations concern synthetic prices only.

### Measurement and slope

A 480-week invented market (seed 31) had equal rise and fall parameters, slope 0.85, level changes +6p at index 130 and −4p at 320, and combined serial and volatility stress. Fitting one change was deliberately wrong. The table gives **point estimates** of A₈ in pre-tax pence-weeks per litre from the dynamic procedure, unconditional on eligibility.

| Observation of wholesale cost | A₈ |
|---|---:|
| Exact refined history | +0.796 |
| Stationary measurement error | −4.073 |
| One-week delay | −2.175 |
| Delayed cuts | −17.008 |
| Delayed rises | +4.225 |

Both sign-dependent fits reached the price lag cap with unresolved BG diagnostics. The same retail and latent paths produced opposite signs. Reflecting price and proxy around constants also reversed A₈ to numerical precision, a useful unit check since the two signed coefficient blocks should exchange roles. A reflection alone would not isolate measurement because it also changes the retail path.

With exact refined costs the imposed unit slope gave −5.719. Giving the dynamic fit the two true dates yielded slope 0.890 and A₈ +4.969, versus 0.674 and +0.796 with one estimated date. Better slope recovery need not imply less area error on a particular finite sample. A single example cannot establish mean bias, size, equivalence or a preference for the simpler model. Compare the same structural cases across both adjustment calibrations before drawing any conclusions.

### Reselection, thresholds and eligibility

- On the latent path above, the selection rule chose one cut at 137. In 39 area refits, 35 chose one cut and four chose two. The adaptive H1 cost order was 0, 1 or 2 across refits. With the experimental fixed-order switch all 39 H1 refits retained q=8, giving nine restrictions. Price-lag BIC, BG stepping, break selection and refitting still ran. Fixing q changes both the original fit and the restricted generator. This compares two procedures, without isolating dimension alone.
- On the four 1,068-week synthetic timing fixtures the unconstrained threshold rejected two original fits on overlap and lost 25 and 28 of 49 refits in the others. Requiring the existing 20% strict sign shares **during** the search retained all 196 draws. The candidate grid was unchanged. An empty intersection with any regime withholds the fit. This changes the estimator and could concentrate estimates on a boundary. The zero split remains the default.
- On a 240-week synthetic control (seed 13), the maintained D16 gate passed both petrol benchmarks and the stricter gate failed both. Both gates withheld the unrelated walk. A noisy equal-sum example passed the maintained gate for Brent only. The real analysis would need to report availability alongside conditional errors. Gate failures and numerical failures have separate meanings.
- With 39 draws per fit, the exact joint control produced all 14 secondary slots and the refined-exact case marked eight as unknown. This checks assembly only. With 39 survivors, the minimum two-sided probability is 0.05. Such a run cannot validate Holm at the intended resolution.

The prototype uses the project ADF, KPSS, Zivot–Andrews and Gregory–Hansen C routines. It runs the eligibility decision once per outer sample and the ordinary resampling procedure inside an eligible fit. It does not repeat the entire eligibility gate on every bootstrap draw. Simulating a full reporting rule in the outer loop would test unconditional performance and allow separate tabulation among eligible samples. It does not prove selective inference conditional on any particular empirical history.

## Software boundaries

- [preview.py](../src/rf/validation/preview.py) validates the proposed pair list, expands every diagnostic and candidate assignment and reports the maximum workload. It never creates a runnable plan. Final candidate fields remain empty. Tests independently solve response paths in levels and check the truth of every assignment. The optional verify_bundle check compares a complete collection of run headers against input digests supplied separately, the current code, candidate settings and explicit finalists. Its tests use fabricated headers. It cannot authenticate the external pins themselves.
- [review.py](../src/rf/validation/review.py) is an opt-in scorer. It recomputes plus-one probabilities from stored draws and applies the draft dual checks. Legacy interval flags in inference.intervals still describe interval geometry. A probability at most 0.05 governs the proposed raw decision with an additional strict containment condition for equivalence. The original interval misses remain a separate size gate. Original and bootstrap scales are retained so invalid studentisation can be counted without discarding valid basic or percentile draws.
- The scorer separates a missing planned record, numerical withholding, an unavailable fuel and a null of unknown truth. It checks identifiers before ordering pairs and never substitutes a new draw. Fixed tie order resolves equal screen scores. The proposed final_gates summary expects 26 complete pair reports, with explicit structural absences. It requires marginal validity for either claim and separately applies the corresponding family gate. A primary family error alone leaves the equivalence family intact and conversely. This interpretation needs approval. A missing mandatory pair report blocks the summary. A withheld pair blocks each applicable family for that cell. The scorer alone cannot authorise a final run or establish that two independently supplied ledgers share the same provenance.
- [lab.py](../src/rf/validation/lab.py) contains the synthetic joint control, eligibility checks and stress candidates. [check_synthetic_lab.py](../scripts/check_synthetic_lab.py) contains the small development fixtures. It is separate from the runner. The lab has no historical market-data entry point. Its hand-picked parameters are engineering probes, without claims of empirical calibration.
- The research runner now records paths, overlap, scales and failed-draw indices. It checks row identities, benchmark, draw budget and settings digest against the checkpoint. Historical demos remain readable. Source changes intentionally invalidate resume against an earlier code identity. Preserve those databases and use distinct names for future plans. The larger records require a new storage estimate.

## Timing and numerical checks

[benchmark_validation_kernels.py](../scripts/benchmark_validation_kernels.py) generates one 1,068-week series. Each row below is the median of five timings of eight calls, divided by eight. Windows, Ryzen 5 5600, Python 3.12.15, one process with numerical thread limits set to one. The script checks equality before timing. Timings vary with load.

| Operation | q, r | Reference ms | Optimised ms | Ratio |
|---|---|---:|---:|---:|
| A₈ and gradient | 2, 1 | 7.074 | 0.224 | 31.51× |
| Price recursion | 2, 1 | 7.019 | 2.924 | 2.40× |
| Threshold | 2, 1 | 19.032 | 1.360 | 14.00× |
| A₈ and gradient | 8, 8 | 24.733 | 0.339 | 72.88× |
| Price recursion | 8, 8 | 11.075 | 2.993 | 3.70× |
| Threshold | 8, 8 | 59.487 | 1.852 | 32.12× |

Independent numerical checks include extreme scales, zero and near-zero coefficients, long horizons, lag padding, two slope shifts, tied and ill-conditioned searches and comparison of full synthetic resampling records. The A₈ routine batches the same central differences and recalculates the branch on each perturbed path. The recursion keeps the same row dot product. The threshold calculation uses the identity that an intercept, u and max(u−τ,0) span the original pair of split terms with the intercept. Residualising once leaves a single partial regression per candidate. Near ties, weak residual variation and poorly conditioned designs fall back to the exhaustive reference.

These timings do not cover the complete workflow. Keep the earlier provisional budget until the agreed runner, diagnostics and storage have been benchmarked together.

The H1 score uses the negative logarithm of the chi-squared tail. Some extremely large statistics yield zero survival probabilities in floating-point arithmetic. For those cases only, the implementation evaluates the same tail using the scaled complementary error function and the incomplete gamma recurrence in log space. Checks use the exact exponential and Erlang tails for two and four degrees of freedom, and the standard normal identity for one degree of freedom.

## Outstanding decisions

1. Approve or revise the proposed primary scope, error and failure rules, experimental calibrations, promotion rule and budgets. Record decisions and prior exposure before any screen.
2. Decide whether the constrained threshold, fixed H1 order and joint-proxy exercises stay developmental or become separately budgeted stress designs. The 399-draw grid cannot attain 0.05/14 for a two-sided first Holm rejection. With two-sided plus-one probabilities, at least 559 surviving draws are needed. With up to 5% failures, 588 requested draws guarantee at least 559 survivors among non-withheld fits. This is only a resolution floor.
3. Freeze input and code hashes, screen assignment, scoring, final stopping and eligibility scope. Test a complete cross-run ledger before dispatch. No confirmatory work until Checkpoint A, an approved protocol and an annotated registration tag.
