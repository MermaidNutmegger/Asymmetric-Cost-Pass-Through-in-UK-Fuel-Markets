# Proposed analysis protocol

**Draft for review · 12 December 2026** · [Decision history](DECISIONS.md) · [Sources](SOURCES.md) · [Replication](REPLICATION.md)

The [pre-registration validation design](VALIDATION.md) records subsequent challenges to the static first stage, H1 priority, lag and break selection and interval construction. The sections below preserve the earlier baseline for comparison. No specification has qualified for confirmatory use.

## What was known before registration

I saw the national price chart, tax checks, unit-root and cointegration results, the independent review and its suggested breaks, and the archive coverage before drafting this revision. I also examined the break profiles, alternative timing and CPI results, counts of older quotes and an illustrative power calculation. These are exploratory. The rules below are prospective for the asymmetric models only. I will freeze input hashes, code and the decision log before the first confirmatory estimate. Any subsequent change requires dated justification, disclosure of results already seen and explicit approval.

## Sample, taxes and cost timing

National series are in nominal pence/litre. Use Monday week keys from 26 June 2006 through 7 December 2026, the common complete window for both New York Harbor fuel grades. Estimate petrol and diesel separately, each with its refined cost and separately with Brent. US grades, geography and transport costs differ from UK purchases. A wholesale quotation can precede or follow a retailer's purchase of the inventory sold at the pump. The spread covers several supply-chain stages.

Use the actual later printed date if present. For holiday labels, advance to the next England and Wales working morning unless this contradicts the published tax basis. In that case retain the printed date for both taxes and the cost cutoff (31 August 2009 and 3 January 2011). This convention does not establish when the survey was conducted. DESNZ Methodology A5 supports this convention, with uncertain consistency historically. Remove VAT before subtracting duty using the inferred survey date. Retain the published tax columns and a printed-label reconstruction. Report the two conflicts identified in D7 separately.

Convert quotes and USD/GBP into sterling daily. Average the seven calendar days **ending the day before** the UK survey. Independently carry quotes and FX forward within D6 limits. A normal Friday thus gets three days' weight before Monday. The aim is to exclude later same-day market information. These are historical quotation dates, so no claim is made about real-time publication availability. Compare an equal-weight mean of the last five dates with both series observed, the last available prior quote, the old inclusive printed and working-day windows, and the day before the printed label. A label-day quote cannot affect that last variant. For a Tuesday survey a Monday may legitimately precede it.

## Integration, breaks and eligibility

1. Report ADF with BIC up to 12 lags and KPSS with automatic bandwidth, constants in differences, both constant and constant plus trend in levels. Use 5% critical values and KPSS probability bounds. Also report Zivot–Andrews intercept and intercept-plus-trend breaks using BIC, 15% trimming and maximum lag 12. The tests have different nulls and can disagree. Large shocks in 2008, 2020 and 2022 complicate inference.
2. Require stationarity-compatible first differences (ADF rejects, KPSS does not). Treat I(1) as a maintained assumption for both refined pairs and both Brent comparisons. Report mixed level tests beside the estimates and label inference conditional on integration. This replaces a hard ADF screen after observing near-threshold values. A single level rejection cannot demote a fuel. Withhold an ECM if either series fails the differences check or if both deterministic variants agree on stationary levels across ADF and Zivot–Andrews rejections and KPSS non-rejection. Repeat the stricter original screen (both level variants require ADF and Zivot–Andrews non-rejection and KPSS rejection) as a sensitivity. It leaves refined petrol unavailable. Retain all Holm slots throughout. A differences-only redesign requires separate approval.
3. Keep the stable-intercept Engle–Granger model as a comparator. Report the fitted slope and test residuals using MacKinnon cointegration critical values. For the proposed primary relation use the Gregory–Hansen C model for **every** pair. This replaces the original constant-intercept rule following the audit. Compare C/S with a slope shift as a sensitivity. Never choose between C and C/S by the smaller p-value.
4. For each cut from floor(0.15T) through floor(0.85T) inclusive, let the first k observations precede the shift. Regress price on a constant, cost and a step after k. Add step times cost for C/S. Select the most negative residual ADF without another constant, BIC up to 12 lags at each cut. Use the earliest minimum for ties. For one regressor the approximate 5% cutoffs are −4.61 (C) and −4.95 (C/S). Report the full profile. These tests address no cointegration allowing a break. They do not prove a break or identify its cause.
5. Require C rejection for confirmatory ECM eligibility. Do not substitute C/S or stable Engle–Granger if C fails. Require at least 20% each of strictly positive and strictly negative lagged errors in **each** regime before interpreting H3. This overlap rule was introduced after observing the imbalance. Report the actual shares. If one side is sparse, mark H3 unavailable and withhold equilibrium-based headline responses pending review. Show within-regime fits alongside pooled estimates. The break search is exploratory and inference after selection is approximate.
6. For eligible pairs assess a long-run slope of one with dynamic OLS, the same step, four leads and lags plus current cost differences, Bartlett HAC with eight lags, a two-sided 5% test and 95% interval. Leads are nuisance controls for this retrospective test only. Report uncertainty conditional on the cut and a sensitivity reselecting it in bootstrap samples. Do not use static OLS standard errors. For C/S report both slopes and a joint unit-slope restriction.

## National equations

Let \(D_t=1[t>k]\), \(p_t\) denote pre-tax price, and \(c_t\) the matched cost. The C model fixes \(\lambda=0\). The stable comparison also fixes \(\delta=0\).

\[
u_t=p_t-(a+b c_t+\delta D_t+\lambda D_t c_t).
\]

For any signed variable, \(x^+=\max(x,0)\), \(x^-=\min(x,0)\). A positive residual means price above fitted equilibrium. Estimate

\[
\Delta p_t=\alpha+\psi\Delta D_t+
\sum_{i=0}^{q}(\beta_i^+\Delta c_{t-i}^{+}+\beta_i^-\Delta c_{t-i}^{-})+
\sum_{j=1}^{r}\gamma_j\Delta p_{t-j}+
\theta^+u^+_{t-1}+\theta^-u^-_{t-1}+\epsilon_t .
\]

Here the sign split applies to the change in cost. The one-week pulse absorbs a discontinuity at the selected cut. Omit it for the stable model. Both adjustment coefficients should be negative. Include impact since the survey follows the cost window. Select q=0–8 and r=1–8 by BIC jointly on common rows, then by smaller total lag and smaller q. Refit on all eligible contiguous observations. Use Newey–West with Bartlett weights and eight lags. Report residual ACF, Ljung–Box at 12 and 24 weeks, Breusch–Pagan and regime stability. Super-consistent first-stage estimation supports conventional asymptotics under stable within-regime cointegration and regularity. It does not remove break-selection uncertainty.

**Tests.** H1 jointly equates rise and fall coefficients lag by lag, H2 equates their sums and H3 equates adjustment coefficients. Holm-adjust the two refined H1 tests at 5%. A secondary Holm family covers refined H2 and H3 and all three Brent tests for each fuel (ten slots). Preserve unavailable slots as p=1 for adjustment only. Report them as unavailable and state why. This rule followed the initial diagnostics. Report all raw and adjusted probabilities. Treat DOLS and sensitivity tests as supporting evidence.

**Dynamics.** Start in the post-shift equilibrium with zero lagged changes. Hold the regime fixed. Compare permanent ±10p cost steps with a zero-shock path. Week 1 includes impact. Update the price lags, fitted equilibrium and signed residual every week. Report signed pre-tax responses at weeks 1, 2, 4 and 8 and the paired difference in magnitudes. Label any sign reversal. Do not sum cost coefficients as a substitute.

**Uncertainty.** Generate 1,999 moving-block draws with seed 20261212. Condition on observed costs. Centre innovations by regime and sample overlapping blocks of ceil(T^(1/3)) within regimes. Initialise with observed lags, generate prices recursively with the original break pulse, repeat the C search and refit both stages in each draw. Keep selected lag orders fixed. Repeat with the cut fixed to show sensitivity. Report percentile 95% pointwise bands, break-date distribution, non-rejections, singular fits and unstable paths. Keep computable draws regardless of significance. Do not replace failures. Withhold bands if more than 5% fail. This is conditional inference and does not resolve all selection risk.

**Sensitivity set.** Report all timing alternatives above, rolling every holiday even across tax changes, omission of both boundary weeks, stale input windows over four days, AIC on the same grid, fixed four and eight lags, no impact term, four and twelve HAC lags, both fuels, both costs, stable and C/S alternatives, longer crude history from 9 June 2003, pre-2022, 2022 onward, 2023 onward and the full window excluding 2022. Drop affected lag rows and keep blocks inside uninterrupted segments. Never concatenate across a gap. For subsamples entirely within one selected regime use that regime’s stable relation. Deflate both price and cost by monthly ONS D7BT divided by 100 through the last published month, and compare with nominal data over exactly those weeks. The real series is retrospective.

**Duty cut.** Train only through 21 March 2022, including all model and break selection. Conditional on subsequent cost movements, reconstruct the pump path under unchanged duty with contemporaneous VAT. Compare with actual prices from 28 March at the same four horizons. Full mechanical reduction is 6p/litre. If the training relation is unsupported, report that limitation. Other simultaneous shocks preclude a simple causal attribution.

## Station protocol

[Station design, safeguards and power](STATION_PLAN.md) is part of this proposal. Its historical role requires explicit agreement before registration.
