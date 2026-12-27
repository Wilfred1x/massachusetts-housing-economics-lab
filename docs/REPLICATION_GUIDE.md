# Replication guide

This guide reproduces the Massachusetts Housing Economics Lab from a fresh clone.
Every municipal statistic, regression, spatial statistic, and publication figure is computed from public Census, BPS, BLS, and TIGER extracts or from documented mathematical identities in the Policy Lab.

**Author:** Wilfred Assolloh, Bunker Hill Community College  
**Contact:** wilfred.assolloh@bhcc.edu

AI-assisted tools were used during project development, including programming, debugging, statistical implementation, cross-checking numerical results, and document preparation.

## 1. Clone and install

```bash
git clone https://github.com/Wilfred1x/massachusetts-housing-economics-lab.git
cd massachusetts-housing-economics-lab
python -m pip install -e ".[dev]"
cd web-react && npm install && cd ..
```

Python 3.11 or later is required. The Census Data API key is optional. If `CENSUS_API_KEY` is unset, the pipeline uses official ACS table-based summary files for 2024 and the Census Bureau `data.census.gov` table endpoint for 2019.

## 2. Fetch and process public data

```bash
python -m scripts.run_pipeline
python -m scripts.run_v7
```

The pipeline:

1. Downloads the 2024 TIGER county-subdivision boundaries for Massachusetts.
2. Fetches BLS CPI-U annual averages for series `CUUR0000SA0`.
3. Fetches ACS 2020–2024 and ACS 2015–2019 tables for all 351 county subdivisions.
4. Fetches Census Building Permits Survey Northeast place files, including the 2020–2024 window.
5. Writes processed municipal files, the missing-rent audit, the data dictionary, the robustness suite, and the spatial results under `data/processed/`.

Missing ACS values remain missing. The 18 municipalities without a published 2020–2024 median gross rent are listed in `data/processed/missing_rent_audit.json`.

## 3. Run tests

```bash
python -m ruff check scripts tests paper
python -m pytest
cd web-react && npm test && npm run build
```

## 4. Generate the publication suite

```bash
python -m paper.publications.build_publications
```

This writes PDF and DOCX files to `paper/output/`, copies them to `web-react/public/`, and copies the v7.0.2 PDFs to `web-react/public/downloads/`.

## 5. Key output files

- `data/processed/municipalities_acs2024.csv`
- `data/processed/missing_rent_audit.json`
- `data/processed/data_dictionary.json`
- `data/processed/analysis_results.json`
- `data/processed/robustness_suite.json`
- `data/processed/spatial_results.json`
- `data/processed/simulator_validation.json`
- `data/processed/mbta_policy_study.json`
- `data/processed/econometric_results.json`
- `data/processed/measurement_error_analysis.json`
- `paper/output/executive_research_brief.pdf`
- `paper/output/main_working_paper.pdf`
- `paper/output/technical_appendix.pdf`

## 6. Live application

https://wilfred1x.github.io/massachusetts-housing-economics-lab/
