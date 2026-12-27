# Massachusetts Housing Economics Lab

**One-click access**

- Live web app: https://wilfred1x.github.io/massachusetts-housing-economics-lab/
- Executive brief PDF: https://wilfred1x.github.io/massachusetts-housing-economics-lab/downloads/executive_research_brief.pdf
- Main working paper PDF: https://wilfred1x.github.io/massachusetts-housing-economics-lab/downloads/main_working_paper.pdf
- Technical appendix PDF: https://wilfred1x.github.io/massachusetts-housing-economics-lab/downloads/technical_appendix.pdf
- v7.0.2 release: https://github.com/Wilfred1x/massachusetts-housing-economics-lab/releases/tag/v7.0.2

Applied economics study of municipal rental prices and multifamily housing supply across all 351 Massachusetts municipalities, including spatial spillovers, ACS measurement error, and the MBTA Communities Act. The post-2021 Section 3A permit estimate is an early enactment-based comparison and does not demonstrate that the law failed.

**Author:** Wilfred Assolloh, Bunker Hill Community College  
**Contact:** wilfred.assolloh@bhcc.edu  
**Version:** 7.0.2

AI-assisted tools were used during project development, including programming, debugging, statistical implementation, cross-checking numerical results, and document preparation.

## What this repository contains

- A reproducible Python pipeline that fetches ACS, Building Permits Survey, CPI-U, and TIGER data
- Descriptive statistics, HC3 OLS models, and a two-period municipality panel
- Linear and constant-elasticity equilibrium solvers, implemented in Python and TypeScript
- An 8-route React application with a 351-town Leaflet map and a clearly labeled hypothetical Policy Lab
- A v7.0.2 publication suite: executive brief, main working paper, and technical appendix
- Replication guide: `docs/REPLICATION_GUIDE.md`

Observed Census values and hypothetical simulator outputs are kept separate throughout the site and the papers.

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
python -m paper.publications.build_publications
python -m pytest
python -m ruff check scripts tests paper
cd web-react && npm test && npm run build
```

The pipeline writes processed files to `data/processed/`, a quality report to `data/processed/data_quality_report.json`, and web bundles to `web-react/src/data/` and `web-react/public/data/`. The publication builder reads those processed files and writes PDF and DOCX outputs to `paper/output/` and `web-react/public/`.

## Repository layout

- `scripts/` — fetch, process, econometrics, equilibrium, and export
- `data/` — processed datasets, GeoJSON, quality report, and data dictionary
- `notebooks/` — executed inspection, econometric, and equilibrium notebooks
- `paper/` — publication sources and generated PDF/DOCX files
- `web-react/` — Vite + React + TypeScript application
- `tests/` — Python integrity, econometric smoke, and simulator tests

## Citation

See `CITATION.cff`. Please cite the ACS, BPS, BLS, and TIGER sources listed in `data/DATA_DICTIONARY.md` when reusing the municipal extracts.
