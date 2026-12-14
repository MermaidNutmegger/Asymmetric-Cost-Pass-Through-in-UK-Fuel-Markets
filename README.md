# Asymmetric Cost Pass-Through in UK Fuel Markets

*Samuel Kenny · Independent economic research · December 2026*

[![tests](https://github.com/MermaidNutmegger/Rockets-Feathers/actions/workflows/tests.yml/badge.svg)](https://github.com/MermaidNutmegger/Rockets-Feathers/actions/workflows/tests.yml)

**Do UK fuel retailers pass on cost increases faster than cost decreases? If so, does local competition affect the size or speed of that asymmetry, and what explanations are consistent with the evidence?**

**Research status** · The analysis plan is a draft. Simulation tools are in place. Full statistical validation and pre-registration are pending. I have yet to estimate asymmetric pass-through on observed retail prices.

[Research design](docs/VALIDATION.md) · [Replication guide](docs/REPLICATION.md) · [Decision log](docs/DECISIONS.md) · [Sources](docs/SOURCES.md)

## Overview

When wholesale prices fall, how long do drivers wait for cheaper fuel? I use more than twenty years of weekly UK prices to study how petrol and diesel respond to changes in fuel costs. I also plan to compare stations facing different numbers of nearby rivals. Before drawing conclusions, I test whether the methods can distinguish genuine differences in price adjustment from patterns that arise even when simulated retailers respond equally to rises and falls.

![Nominal UK pre-tax petrol, diesel, Brent and their differences](reports/national.png)

The shaded band marks 2022, the year of the petrol peak. Across 1,227 weekly observations from 9 June 2003 to 7 December 2026, nominal pre-tax petrol peaked at **106.68p/litre on 4 July 2022**. Diesel peaked at **113.75p/litre on 12 October 2026**. The gaps above Brent include refining, distribution and retail costs and margins. The chart alone cannot establish asymmetric pass-through.

## What is known and what this study adds

Bacon studied how quickly UK petrol prices adjust to cost changes. Greenwood-Nimmo and Shin examined the role of taxation. The Competition and Markets Authority (CMA) adds a practical complication. Retailers buy fuel on different terms, so a wholesale quote can move well before a station replaces its stock.

The [CMA’s December 2026 annual report](https://assets.publishing.service.gov.uk/media/6b1c143425203e1d16fc467a/_Road_fuel_annual_monitoring_report_December_2026__.pdf#page=90) distinguishes higher price levels in less competitive locations from slower responses to cost falls. In paragraph 5.56 it reports no relationship between local competition and feathering during the conflict periods it studied. Paragraph 5.58 discusses diesel supply volatility and inventory management.

I want to see whether that finding carries over to a different sample and public measures of costs and competition. Two stations can charge different prices yet respond equally quickly to a cost fall. Comparing their responses over time helps separate those questions.

## Research design

**National prices.** I remove fuel duty and VAT and convert dollar benchmarks into sterling pence per litre. My proposed comparison uses New York Harbor gasoline and diesel prices as proxies for UK wholesale costs. These include refining margins. Brent crude provides a separate comparison. The baseline cost window covers the seven days before the reconstructed survey date.

I propose two separate experiments starting from the same conditions. In one, costs rise permanently by 10p/litre. In the other, they fall by the same amount. Each week I compare the size of the two responses. The sum of the signed responses over eight weeks (A₈) is positive when the upward response dominates overall and negative when the downward response dominates. Its unit is pre-tax pence-weeks per litre. Translating that into a driver's bill would require a purchase history and an actual sequence of price changes.

**Local competition.** The [station study](docs/STATION_PLAN.md) would compare responses after 7, 14 and 21 days, including periods outside the conflict episodes. The final sample and rival definition remain open. Retailer contracts, inventories and the reasons stations choose their locations remain unobserved, which limits causal interpretation.

## Validation before pre-registration

In exploratory simulations, one proposed method sometimes detected asymmetry even when the simulated pricing rule was symmetric. I plan to measure false positives, bias and interval coverage against known answers. The design also includes cases where different weekly responses cancel over eight weeks.

The [validation design](docs/VALIDATION.md) describes the proposed changes to the [original analysis plan](docs/ANALYSIS_PLAN.md). The [runner guide](docs/VALIDATION_RUNNER.md) includes a small synthetic demonstration. Passing software tests alone cannot qualify an estimator. I will record the final choices in the [decision log](docs/DECISIONS.md) before registration.

## Data availability

| Input | Availability |
|---|---|
| DESNZ weekly petrol and diesel prices | Two unchanged [CSV files](fixtures/desnz) under the Open Government Licence |
| Duty and VAT | [Dated rates](src/rf/costs.py) checked against the published tables |
| EIA fuel prices, Bank of England exchange rates, ONS inflation and holiday calendars | Verified locally against [recorded editions](src/rf/editions.json). Historical versions may change. |
| Fuel Finder | Private snapshots. The scheduled checker uses the official API and keeps an independent archive as backup. The [collection guide](docs/COLLECTION.md) explains how official records are kept separate. |

## Reproduce the price peaks

From the repository root with Python 3.12, create and activate an environment.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
```

In Windows PowerShell use these two commands instead.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Then run the following on either platform.

```sh
python -m pip install -r requirements.lock
python -m pip install -e .
python -m rf.replication
```

After installation the peak check runs offline. The [replication guide](docs/REPLICATION.md) covers the chart, diagnostics, tests and data limitations. The [glossary](docs/GLOSSARY.md) is a work in progress.

## Selected references

- [Bacon, R. W. (1991)](https://doi.org/10.1016/0140-9883%2891%2990022-R). Rockets and feathers: the asymmetric speed of adjustment of UK retail gasoline prices to cost changes. *Energy Economics*, 13(3), 211–218.
- [Greenwood-Nimmo and Shin (2013)](https://eprints.whiterose.ac.uk/id/eprint/76723/1/1_s2.0_S0165176513004278_main.pdf). UK retail energy prices, asymmetric adjustment and taxation.
- CMA (2026). [August monitoring report](https://www.gov.uk/government/publications/enhanced-road-fuel-monitoring-report-august-2026) and [December annual report](docs/SOURCES.md), chapter 5.

## Attribution

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Sources include DESNZ, HMRC and ONS. Oil price data from the U.S. Energy Information Administration, retrieved 12 December 2026. Exchange rates from the Bank of England Database.

This independent project has no affiliation with the agencies listed above. The [MIT licence](LICENSE) covers the code. Each data source retains its [own terms](docs/SOURCES.md).

[AI use and disclosure](DISCLOSURE.md) · [Research engineering and the proposed literature workflow](research/literature/README.md)
