# Rockets & Feathers

**Do UK fuel retailers pass on cost increases faster than cost decreases? And if so, does local competition change that, and what does the answer tell us about why the asymmetry exists?**

[![tests](https://github.com/MermaidNutmegger/Rockets-Feathers/actions/workflows/tests.yml/badge.svg)](https://github.com/MermaidNutmegger/Rockets-Feathers/actions/workflows/tests.yml)

**Research status** — Data checks and exploratory diagnostics are in progress. The analysis plan is a draft. No confirmatory pass-through estimates are available.

[Bacon (1991)](https://doi.org/10.1016/0140-9883%2891%2990022-R) examined whether UK petrol prices adjust at different speeds to rising and falling costs. This project also considers how nearby competitors might affect that response. I compare UK pump prices with refined-fuel benchmarks and Brent crude, then examine what station records can reveal about consumer search, coordination and inventory costs.

[Analysis plan](docs/ANALYSIS_PLAN.md) · [Decision log](docs/DECISIONS.md) · [Data sources and licences](docs/SOURCES.md)

## What is known and what this study adds

[Greenwood-Nimmo and Shin (2013)](https://eprints.whiterose.ac.uk/id/eprint/76723/1/1_s2.0_S0165176513004278_main.pdf) used a nonlinear distributed-lag model to study UK retail energy prices and taxation. The [CMA’s August 2026 monitoring report](https://www.gov.uk/government/publications/enhanced-road-fuel-monitoring-report-august-2026) describes delayed retail responses to wholesale falls and differences in how retailers purchased diesel. The timing of a wholesale quote need not match when a station bought its stock.

The [CMA’s December 2026 annual report](https://assets.publishing.service.gov.uk/media/6b1c143425203e1d16fc467a/_Road_fuel_annual_monitoring_report_December_2026__.pdf#page=90) distinguishes higher price levels in less competitive locations from slower responses to cost falls. In paragraph 5.56 it reports no relationship between local competition and feathering during the conflict periods it studied. Paragraph 5.58 discusses diesel supply volatility and inventory management.

I propose an independent check using public benchmarks and station snapshots. For petrol and diesel separately, I compare how much of a 10p cost rise and fall reaches drivers after 7, 14 and 21 days in places with different numbers of nearby rivals. I use all eligible dates, including periods outside the conflict episodes. This can test whether the CMA finding carries over to another sample and measurement method. Retailer contracts, actual inventories and the reasons stations locate where they do remain unobserved.

## Setup

Requires Python 3.12 or later.

```
python3.12 -m venv .venv        # Windows: py -3.12 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.lock
pip install -e .
pre-commit install
pytest
```

## National comparison

Run `python -m rf.replication` for the two nominal pre-tax peaks from DESNZ. This check uses the two included OGL CSVs and runs offline. For the full comparison run `python -m rf.replication --all`, then `python -m rf.overview`. The latter uses the seven calendar days ending before the reconstructed UK survey morning. Frozen source hashes prevent a revised download from silently changing the results. If a publisher has revised a file, an exact rebuild needs the recorded vintage. See [replication notes](docs/REPLICATION.md). See the [source register](docs/SOURCES.md) for release hashes, attribution and terms, and [decision log](docs/DECISIONS.md) for open timing choices.

For the initial printed-date checks run `python -m rf.groundwork`. Run `python -m rf.breaks` for the revised timing, structural changes and inflation sensitivities. This writes the diagnostics and signed residuals under `data/processed/groundwork/`. KPSS prints a warning outside its tabulated range. Read the bounds recorded in the CSV. Updates can revise historical values, so preserve the logged editions for replication.

## Station data

See the [private collection guide](docs/COLLECTION.md) for setup, monitoring and recovery. The [source log](docs/SOURCES.md) records the exact files used.

## Attribution

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Sources include DESNZ, HMRC and ONS. Oil price data from the U.S. Energy Information Administration, retrieved 12 December 2026. Exchange rates from the Bank of England Database.

Bacon, R. W. (1991). Rockets and feathers: the asymmetric speed of adjustment of UK retail gasoline prices to cost changes. *Energy Economics*, 13(3), 211–218.

## Licence

Code is released under the MIT licence (see `LICENSE`). Data are not covered by that licence: each source keeps its own terms, recorded in `docs/SOURCES.md`.
