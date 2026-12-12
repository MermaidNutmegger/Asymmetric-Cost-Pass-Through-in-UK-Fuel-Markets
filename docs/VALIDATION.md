# National validation before registration

12 December 2026 · Design under review · [Settings](../config/validation.toml) · [Decision history](DECISIONS.md)

## Question and boundary

Do UK fuel retailers pass on cost increases faster than cost decreases? If so, does local competition affect the size or speed of that asymmetry, and what explanations are consistent with the evidence?

I want to know how often the proposed methods find a difference when the truth is known. The earlier plan used a static long-run regression. In exploratory simulations a biased slope sometimes left predictable variation in the estimated equilibrium error. Short-run responses then appeared asymmetric even under symmetric pricing. The mechanism and magnitude depend on the simulated process and cost path. Changing the first stage alone does not establish reliable inference.

The validation package only simulates retail prices. It has no path from a retail download to a fitted model. The market input builder uses dated holiday and tax rules, two known non-Monday labels, exchange rates and EIA prices. The historical paths are conditioning information. This does not establish economic exogeneity. Existing exploratory information includes the published price chart, weekly change standard deviations (0.94p petrol and 1.11p diesel), long-run diagnostics and proposed break dates. Log any additional use of retail outcomes first.

The original national workflow remains separate. The baseline [analysis plan](ANALYSIS_PLAN.md) is a record of the earlier proposal. The changes here are candidates for the next draft. No real-price asymmetry estimate, registration tag or test qualification follows from passing software checks.

## What the tests measure

Let R⁺ and R⁻ be signed responses relative to a no-shock path, using separate permanent +10p and −10p cost experiments from the same post-shift starting state. Week 1 includes impact. The candidate primary statistic is

\[
A_8=\sum_{h=1}^8 (R_h^+ + R_h^-).
\]

The unit is pre-tax pence-weeks per litre across the paired experiments. A positive value means the upward response dominates in aggregate. Report the opposite direction equally. Plot both paths including reversals and show gaps at weeks 1, 2, 4 and 8. The week-four gap is a key secondary description. Neither a particular sequence of purchases nor a single 56-day consumer bill follows from this statistic.

| Question | Candidate procedure |
|---|---|
| Is A₈ zero? | Unrestricted recursive bootstrap. Test both directions. Include full symmetry and two distinct offsetting paths whose true areas are numerically zero. |
| Are short-run coefficients equal at each lag (H1), equal in sum (H2), or are adjustment speeds equal (H3)? | Fit only the tested restriction and centre its residuals within regime. Generate under that null and refit unrestricted. Allow short-run asymmetry under H3. |
| Is the gap practically small? | Secondary equivalence assessment at ±4 pence-weeks per litre. Require both one-sided tests to pass. At unadjusted 5% the 90% interval must lie strictly inside the margin. Validate at both boundaries before making equivalence claims. |

Holm-adjust primary A₈ probabilities across the two refined fuels. Keep equivalence separate across both fuels. The proposed secondary family has 14 slots (six refined H tests and eight Brent A₈/H tests). Preserve unavailable slots at one for adjustment and display them as unavailable. No headline from an unadjusted interval alone. A₈ can be indistinguishable from zero while H1 detects different short-run paths. A significant A₈ with an inconclusive H1 does not identify its cause. Failure to detect either difference does not establish equivalence.

## Candidates and safeguards

1. Compare static, dynamic and unit-slope first stages. The dynamic version uses lagged levels with signed short-run changes and the maximum lag orders. Estimate the slope as the negative ratio of the cost and price level coefficients, then refit the intercept and shift with this slope fixed. Reject non-negative price adjustment. Stress the unit restriction under non-unit truth. Grade and geography differences make full pass-through a benchmark.
2. Keep Gregory–Hansen C for the original eligibility question. Date the shift by the earliest minimum of the least-squares residual sum of squares over the same trimmed grid. Preserve both dates and report uncertainty. In the exploratory petrol comparison the dates differ by 123 weeks. Compare stable, single-shift, sequential two-shift and selected specifications. Compare both intercept and slope changes. Simulate gradual change explicitly.
3. The second-shift diagnostic conditions on the first estimated shift. It approximates residual persistence by an AR(1), holds costs fixed and repeats dating on 199 one-shift samples. A simulated exceedance share at most 5% selects the second shift in the selection experiment. This calibration was developed after raw BIC frequently preferred two shifts. Preserve the earlier disclosure. Assess wrong selections, coverage and bias for the full rule.
4. Select lags on common rows by BIC. Test Breusch–Godfrey orders 4 and 12, stepping the price lag up to eight when either rejects at 5%. Record every step and unresolved dependence. Keep the zero split as reference and re-estimate the alternative threshold over the central 70% of lagged errors. Require at least 20% positive and negative lagged errors per regime. Report threshold results as sensitivities.
5. The petrol fallback uses eight lags of price and signed cost changes and no equilibrium feedback. A level shift can still contaminate a difference as a pulse. Test this fallback separately and only use it if the equilibrium candidates fail and the fallback qualifies. H3 is unavailable.
6. Draw overlapping blocks of ceiling(T^(1/3)) centred residuals within each regime. Repeat break count selection where enabled, break dating, first stage, BIC, BG steps and threshold search in each draw. Withhold inference if more than 5% fail. Preserve reasons and never replace draws. Compare basic, percentile and studentised intervals. Use Weibull order statistics and record surviving draws. The candidate studentisation uses a conditional delta-method scale, which requires coverage checks.

## Selection and reproducibility

- The screening and final random streams use distinct roots. The screening seed is in the settings. [Final commitment](../config/validation-final.sha256) is SHA-256 of 16 private bytes generated before screening. Keep those bytes private until finalists, cell assignments and settings are frozen. Publish the revealed seed with verification instructions after that point. Derive paired streams from stage, stable cell number and sample number. Use the same cell number for paired fuels. Never include the estimator identity in that key.
- Stress both fuels and cost types, two adjustment calibrations, symmetric dynamics, offsetting paths, both directional alternatives, short-run-only and correction-only changes. Compare correlated innovations at 0, 0.5 and 0.8. Assess familywise errors with both nulls true and with one true. Do not estimate correlations from retail outcomes.
- For conventional screening, eliminate on more than 21 rejections in 200 independent null samples. This count does not apply to pooled warp-speed estimates. Final cells require 500 fresh samples and 399 bootstrap draws per sample. A subsequent empirical run would use 1,999 draws. No empirical interval type has been chosen.
- Under zero area, require observed size ≤7.5% and upper 95% Wilson bound ≤10% (at most 36 in 500). Else require 92–98% interval coverage. Require absolute mean bias ≤max(1, 0.10 × |true area|) in pence-weeks per litre. Report Monte Carlo uncertainty and wrong-sign frequency. Report power only for qualified procedures. Count incomplete cells separately and do not qualify them.
- Stop after one frozen round. No seed redraws or post-failure estimator substitutions. Rerun only for a documented implementation defect with the same seeds. Both, one or neither fuel may qualify. Ineligible results remain indicative.

## Before a long run

A [resumable runner](VALIDATION_RUNNER.md) now supports bounded sessions and a synthetic demonstration. It schedules no experiment. Still to freeze are the exact cell manifest, compute limit, finalist rule and treatment of selection uncertainty. In particular, H1 has a changing number of restrictions after lag reselection. The candidate ranks by the chi-squared tail for each dimension before bootstrap calibration. Compare this choice with fixed-dimension tests before relying on it. The 95% and 90% interval checks are marginal diagnostics. Validate multiplicity control and equivalence boundary errors separately.

Run `python -m pytest -q -W error tests/validation` for short checks. Entry points are in [experiment.py](../src/rf/validation/experiment.py), [inference.py](../src/rf/validation/inference.py) and [audit.py](../src/rf/validation/audit.py). The isolated implementation adapts the supplied research proposal at revision 9de93ad. Its exploratory results, raw inputs and proposed registrations are excluded.
