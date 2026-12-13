# Glossary

Working outline. Definitions and project examples are still in preparation. The links give a starting point for each topic. Some entries cover alternatives considered during design.

- [A. Economics and industrial organisation](#a-economics-and-industrial-organisation)
- [B. Time-series econometrics](#b-time-series-econometrics)
- [C. Inference, testing and simulation](#c-inference-testing-and-simulation)
- [D. Mathematics and computation](#d-mathematics-and-computation)

## A. Economics and industrial organisation

### Cost pass-through

- **Definition**
- **Why it matters here**
- **Related reading** [README.md](../README.md)
- **Reference**

### Asymmetric price adjustment (rockets and feathers)

- **Definition**
- **Why it matters here**
- **Related reading** [README.md](../README.md)
- **Reference**

### Feathering

- **Definition**
- **Why it matters here**
- **Related reading** [README.md](../README.md)
- **Reference**

### Retail spread

- **Definition**
- **Why it matters here**
- **Related reading** [overview.py](../src/rf/overview.py)
- **Reference**

### Crude oil versus refined-product cost

- **Definition**
- **Why it matters here**
- **Related reading** [overview.py](../src/rf/overview.py)
- **Reference**

### Consumer search explanation

- **Definition**
- **Why it matters here**
- **Related reading** [STATION_PLAN.md](STATION_PLAN.md)
- **Reference**

### Tacit coordination and focal prices

- **Definition**
- **Why it matters here**
- **Related reading** [STATION_PLAN.md](STATION_PLAN.md)
- **Reference**

### Inventory (cost-based) explanation

- **Definition**
- **Why it matters here**
- **Related reading** [STATION_PLAN.md](STATION_PLAN.md)
- **Reference**

### Local competition and market power

- **Definition**
- **Why it matters here**
- **Related reading** [STATION_PLAN.md](STATION_PLAN.md)
- **Reference**

### Zonal (centralised) pricing

- **Definition**
- **Why it matters here**
- **Related reading** [STATION_PLAN.md](STATION_PLAN.md)
- **Reference**

### Price dispersion

- **Definition**
- **Why it matters here**
- **Related reading** [STATION_PLAN.md](STATION_PLAN.md)
- **Reference**

### Price leadership

- **Definition**
- **Why it matters here**
- **Related reading** [STATION_PLAN.md](STATION_PLAN.md)
- **Reference**

### Price cycles

- **Definition**
- **Why it matters here**
- **Related reading** [STATION_PLAN.md](STATION_PLAN.md)
- **Reference**

### Endogenous station location

- **Definition**
- **Why it matters here**
- **Related reading** [STATION_PLAN.md](STATION_PLAN.md)
- **Reference**

### Poverty premium

- **Definition**
- **Why it matters here**
- **Related reading** [STATION_PLAN.md](STATION_PLAN.md)
- **Reference**

### Fuel duty and VAT

- **Definition**
- **Why it matters here**
- **Related reading** [costs.py](../src/rf/costs.py)
- **Reference**

### Nominal and real prices

- **Definition**
- **Why it matters here**
- **Related reading** [costs.py](../src/rf/costs.py)
- **Reference**

### Exchange-rate conversion

- **Definition**
- **Why it matters here**
- **Related reading** [costs.py](../src/rf/costs.py)
- **Reference**

### Pence-weeks per litre and the cumulative asymmetry area (A_H)

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

## B. Time-series econometrics

### Stationarity and unit roots

- **Definition**
- **Why it matters here**
- **Related reading** [groundwork.py](../src/rf/groundwork.py)
- **Reference**

### Augmented Dickey–Fuller test

- **Definition**
- **Why it matters here**
- **Related reading** [groundwork.py](../src/rf/groundwork.py)
- **Reference**

### KPSS test

- **Definition**
- **Why it matters here**
- **Related reading** [groundwork.py](../src/rf/groundwork.py)
- **Reference**

### Cointegration

- **Definition**
- **Why it matters here**
- **Related reading** [groundwork.py](../src/rf/groundwork.py)
- **Reference**

### Engle–Granger two-step method

- **Definition**
- **Why it matters here**
- **Related reading** [groundwork.py](../src/rf/groundwork.py)
- **Reference**

### MacKinnon critical values

- **Definition**
- **Why it matters here**
- **Related reading** [groundwork.py](../src/rf/groundwork.py)
- **Reference**

### Equilibrium error

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Error correction model

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Asymmetric error correction model

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### One-step error correction model

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Finite-sample bias of the static long-run regression

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Super-consistency

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Generated regressor

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Dynamic OLS

- **Definition**
- **Why it matters here**
- **Related reading** [ANALYSIS_PLAN.md](ANALYSIS_PLAN.md)
- **Reference**

### Structural break

- **Definition**
- **Why it matters here**
- **Related reading** [breaks.py](../src/rf/breaks.py)
- **Reference**

### Gregory–Hansen test

- **Definition**
- **Why it matters here**
- **Related reading** [breaks.py](../src/rf/breaks.py)
- **Reference**

### Least-squares break dating

- **Definition**
- **Why it matters here**
- **Related reading** [breaks_ls.py](../src/rf/validation/breaks_ls.py)
- **Reference**

### Trimming

- **Definition**
- **Why it matters here**
- **Related reading** [breaks_ls.py](../src/rf/validation/breaks_ls.py)
- **Reference**

### Second-break diagnostic

- **Definition**
- **Why it matters here**
- **Related reading** [breaks_ls.py](../src/rf/validation/breaks_ls.py)
- **Reference**

### Pulse dummy

- **Definition**
- **Why it matters here**
- **Related reading** [breaks_ls.py](../src/rf/validation/breaks_ls.py)
- **Reference**

### Threshold (split point)

- **Definition**
- **Why it matters here**
- **Related reading** [search.py](../src/rf/validation/search.py)
- **Reference**

### Information criteria and lag selection

- **Definition**
- **Why it matters here**
- **Related reading** [search.py](../src/rf/validation/search.py)
- **Reference**

### Dynamic completeness

- **Definition**
- **Why it matters here**
- **Related reading** [search.py](../src/rf/validation/search.py)
- **Reference**

### Breusch–Godfrey test

- **Definition**
- **Why it matters here**
- **Related reading** [search.py](../src/rf/validation/search.py)
- **Reference**

### Ljung–Box test

- **Definition**
- **Why it matters here**
- **Related reading** [search.py](../src/rf/validation/search.py)
- **Reference**

### HAC (Newey–West) standard errors

- **Definition**
- **Why it matters here**
- **Related reading** [search.py](../src/rf/validation/search.py)
- **Reference**

### Response path

- **Definition**
- **Why it matters here**
- **Related reading** [scenarios.py](../src/rf/validation/scenarios.py)
- **Reference**

### Recursive simulation

- **Definition**
- **Why it matters here**
- **Related reading** [scenarios.py](../src/rf/validation/scenarios.py)
- **Reference**

### Autoregressive process, AR(1)

- **Definition**
- **Why it matters here**
- **Related reading** [scenarios.py](../src/rf/validation/scenarios.py)
- **Reference**

### Random walk

- **Definition**
- **Why it matters here**
- **Related reading** [scenarios.py](../src/rf/validation/scenarios.py)
- **Reference**

## C. Inference, testing and simulation

### Hypothesis test and null hypothesis

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Size

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Power and minimum detectable effect

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Wald test

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Full symmetry versus zero cumulative area

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Delta method

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Bootstrap

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Moving-block bootstrap

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Recursive (model-based) bootstrap

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Sieve bootstrap

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Percentile interval

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Basic (reverse-percentile) interval

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Studentised (bootstrap-t) interval

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Bootstrap bias correction

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Number of bootstrap draws

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Monte Carlo simulation

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Data-generating process and calibration

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Multiple testing and the Holm procedure

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Wilson score interval

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Equivalence testing

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Warp-speed Monte Carlo

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Pre-registration

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION.md](VALIDATION.md)
- **Reference**

### Controlled randomness and seed commitment

- **Definition**
- **Why it matters here**
- **Related reading** [VALIDATION_RUNNER.md](VALIDATION_RUNNER.md)
- **Reference**

### Clustered and Conley standard errors

- **Definition**
- **Why it matters here**
- **Related reading** [STATION_PLAN.md](STATION_PLAN.md)
- **Reference**

### Fixed effects

- **Definition**
- **Why it matters here**
- **Related reading** [STATION_PLAN.md](STATION_PLAN.md)
- **Reference**

## D. Mathematics and computation

### First differences

- **Definition**
- **Why it matters here**
- **Related reading** [ecm.py](../src/rf/validation/ecm.py)
- **Reference**

### Positive and negative parts

- **Definition**
- **Why it matters here**
- **Related reading** [ecm.py](../src/rf/validation/ecm.py)
- **Reference**

### Ordinary least squares and the sum of squared residuals

- **Definition**
- **Why it matters here**
- **Related reading** [ecm.py](../src/rf/validation/ecm.py)
- **Reference**

### Quantiles and percentiles

- **Definition**
- **Why it matters here**
- **Related reading** [inference.py](../src/rf/validation/inference.py)
- **Reference**

### Finite-difference derivatives

- **Definition**
- **Why it matters here**
- **Related reading** [inference.py](../src/rf/validation/inference.py)
- **Reference**

### Median-based screening

- **Definition**
- **Why it matters here**
- **Related reading** [unit_audit.py](../src/rf/unit_audit.py)
- **Reference**

### Cryptographic hash (SHA-256)

- **Definition**
- **Why it matters here**
- **Related reading** [REPLICATION.md](REPLICATION.md)
- **Reference**

### Great-circle distance

- **Definition**
- **Why it matters here**
- **Related reading** [STATION_PLAN.md](STATION_PLAN.md)
- **Reference**
