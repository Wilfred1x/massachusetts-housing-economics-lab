# Massachusetts Housing Economics Lab

Live application: https://wilfred1x.github.io/massachusetts-housing-economics-lab/

Empirical research platform examining Massachusetts housing affordability, supply, and rent dynamics across all 351 municipalities.

**Author:** Wilfred Assolloh, Bunker Hill Community College  
**Contact:** wilfredassolloh@gmail.com

AI-assisted tools were used during project development, including programming, debugging, statistical implementation, cross-checking numerical results, and document preparation.

## What this repository contains

- A reproducible Python pipeline that fetches ACS, Building Permits Survey, CPI-U, and TIGER data
- Descriptive statistics, HC3 OLS models, and a two-period municipality panel
- Linear and constant-elasticity equilibrium solvers, implemented in Python and TypeScript
- An 8-route React application with a 351-town Leaflet map and a clearly labeled hypothetical Policy Lab

Observed Census values and hypothetical simulator outputs are kept separate throughout the site.

## Data vintages

- Latest ACS: **2024 5-year estimates (2020–2024)**
- Earlier non-overlapping ACS: **2019 5-year estimates (2015–2019)**
- ACS 2025 5-year estimates were not published at pipeline construction; 2025 1-year ACS does not cover all 351 towns
- Building permits: Census BPS annual place files for 2019, 2024, and 2025
- Real rents: BLS CPI-U `CUUR0000SA0`, base year 2024

The Census Data API now requires a key. The pipeline uses `CENSUS_API_KEY` when it is set. Otherwise it uses official ACS table-based summary files for 2024 and the Census Bureau `data.census.gov` table endpoint for 2019. Missing municipal values remain missing.

## Installation

```bash
python -m pip install -e ".[dev]"
cd web-react && npm install
```

## Reproduction

```bash
python -m scripts.run_pipeline
python -m pytest
python -m ruff check scripts tests
cd web-react && npm test && npm run build
```

The pipeline writes processed files to `data/processed/`, a quality report to `data/processed/data_quality_report.json`, and web bundles to `web-react/src/data/` and `web-react/public/data/`.

## Repository layout

- `scripts/` — fetch, process, econometrics, equilibrium, and export
- `data/` — processed datasets, GeoJSON, quality report, and data dictionary
- `notebooks/` — executed inspection, econometric, and equilibrium notebooks
- `web-react/` — Vite + React + TypeScript application
- `tests/` — Python integrity, econometric smoke, and simulator tests

## Citation

See `CITATION.cff`. Please cite the ACS, BPS, BLS, and TIGER sources listed in `data/DATA_DICTIONARY.md` when reusing the municipal extracts.
