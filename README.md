# Rockets & Feathers

**Do UK fuel retailers pass on cost increases faster than cost decreases? And if so, does local competition change that, and what does the answer tell us about why the asymmetry exists?**

[![tests](https://github.com/MermaidNutmegger/Rockets-Feathers/actions/workflows/tests.yml/badge.svg)](https://github.com/MermaidNutmegger/Rockets-Feathers/actions/workflows/tests.yml)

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

## Station data

See the [private collection guide](docs/COLLECTION.md) for setup, monitoring and recovery. The [source log](docs/SOURCES.md) records the exact files used.

## Licence

Code is released under the MIT licence (see `LICENSE`). Data are not covered by that licence: each source keeps its own terms, recorded in `docs/SOURCES.md`.
