# Rockets & Feathers

**Do UK fuel retailers pass on cost increases faster than cost decreases? And if so, does local competition change that, and what does the answer tell us about why the asymmetry exists?**

[![tests](https://github.com/MermaidNutmegger/Rockets-Feathers/actions/workflows/tests.yml/badge.svg)](https://github.com/MermaidNutmegger/Rockets-Feathers/actions/workflows/tests.yml)

**Research status** — Data checks and exploratory diagnostics are in progress. The analysis plan is a draft. No confirmatory pass-through estimates are available.

[Bacon (1991)](https://doi.org/10.1016/0140-9883%2891%2990022-R) examined whether UK petrol prices adjust at different speeds to rising and falling costs. This project also considers how nearby competitors might affect that response. I compare UK pump prices with refined-fuel benchmarks and Brent crude, then examine what station records can reveal about consumer search, coordination and inventory costs.

[Analysis plan](docs/ANALYSIS_PLAN.md) · [Decision log](docs/DECISIONS.md) · [Data sources and licences](docs/SOURCES.md)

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

Run `python -m rf.national` to retrieve current editions. Run `python -m rf.overview` to rebuild the chart from the latest verified local inputs. The chart covers 1,227 UK weeks from 9 June 2003 to 7 December 2026. It uses a trailing seven-calendar-day mean of daily sterling Brent costs ending on the published label. See the [source register](docs/SOURCES.md) for release hashes, attribution and terms, and [decision log](docs/DECISIONS.md) for open timing choices.

For the preliminary tests, retrieve refined prices once with `python -c "from rf.national import download_products; download_products()"`, then run `python -m rf.groundwork`. This writes the diagnostics and signed residuals under `data/processed/groundwork/`. KPSS prints a warning outside its tabulated range. Read the bounds recorded in the CSV. Updates can revise historical values, so preserve the logged editions for replication.

## Station data

See the [private collection guide](docs/COLLECTION.md) for setup, monitoring and recovery. The [source log](docs/SOURCES.md) records the exact files used.

## Attribution

Bacon, R. W. (1991). Rockets and feathers: the asymmetric speed of adjustment of UK retail gasoline prices to cost changes. *Energy Economics*, 13(3), 211–218.

OpenAI Codex assisted with research design, implementation, testing, preliminary diagnostics and documentation.

## Licence

Code is released under the MIT licence (see `LICENSE`). Data are not covered by that licence: each source keeps its own terms, recorded in `docs/SOURCES.md`.
