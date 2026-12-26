# Data dictionary

All municipal records are keyed by the 10-digit Census `GEOID` for Massachusetts county subdivisions (state FIPS `25` + county FIPS + county-subdivision FIPS). Missing values are stored as empty / `null`. Census jam values such as `-666666666` are treated as missing.

## Geography and identifiers

| Variable | Unit | Source |
| --- | --- | --- |
| `geoid` | 10-digit Census GEOID | TIGER/cartographic boundary `cb_2024_25_cousub_500k` |
| `name` | Municipality name | TIGER `NAME` |
| `namelsad` | Name and legal/statistical area description | TIGER `NAMELSAD` |
| `county_fips` | 3-digit county FIPS | TIGER `COUNTYFP` |
| `county_name` | County name | TIGER `NAMELSADCO` |

## ACS 5-year estimates

Latest vintage: **2024 ACS 5-year** (2020–2024). Earlier non-overlapping vintage: **2019 ACS 5-year** (2015–2019).

2024 tables were taken from the official ACS table-based summary files:

`https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/`

2019 table-based summary files were not published. The 2019 municipal tables were taken from the Census Bureau dissemination endpoint `https://data.census.gov/api/access/data/table`. If `CENSUS_API_KEY` is set, the pipeline first tries `https://api.census.gov/data/{year}/acs/acs5`.

| Variable | Table / formula | Unit |
| --- | --- | --- |
| `median_gross_rent` | `B25064_001E` | Dollars per month |
| `median_gross_rent_moe` | `B25064_001M` | 90% margin of error |
| `median_hh_income` | `B19013_001E` | Dollars per year |
| `median_hh_income_moe` | `B19013_001M` | 90% margin of error |
| `median_renter_hh_income` | `B25119_003E` | Dollars per year |
| `median_renter_hh_income_moe` | `B25119_003M` | 90% margin of error |
| `population` | `B01003_001E` | Persons |
| `households` | `B11001_001E` | Households |
| `housing_units` | `B25001_001E` | Housing units |
| `occupied_units` | `B25003_001E` | Occupied units |
| `owner_occupied` | `B25003_002E` | Owner-occupied units |
| `renter_occupied` | `B25003_003E` | Renter-occupied units |
| `vacant_for_rent` | `B25004_002E` | Vacant units for rent |
| `rented_not_occupied` | `B25004_003E` | Rented, not occupied |
| `homeownership_rate` | `owner_occupied / occupied_units` | Share |
| `renter_share` | `renter_occupied / occupied_units` | Share |
| `rental_vacancy_rate` | `vacant_for_rent / (renter_occupied + vacant_for_rent + rented_not_occupied)` | Share |
| `rent_burden_30_rate` | `(B25070_007E + … + B25070_010E) / (B25070_001E − B25070_011E)` | Share of computed renter households |
| `severe_rent_burden_50_rate` | `B25070_010E / (B25070_001E − B25070_011E)` | Share |
| `rent_to_income_renter` | `(median_gross_rent × 12) / median_renter_hh_income` | Ratio |
| `rent_to_income_all_hh` | `(median_gross_rent × 12) / median_hh_income` | Ratio |

ACS 5-year dollar estimates are already inflation-adjusted by Census to the final year of the period. Real comparisons across vintages use BLS CPI-U.

## Inflation adjustment

| Variable | Definition |
| --- | --- |
| CPI series | BLS `CUUR0000SA0`, CPI-U, U.S. city average, all items, NSA, annual averages (period M13) |
| Base year | 2024 |
| `cpi_factor_to_base` | `CPI_2024 / CPI_year` |
| `median_gross_rent_real` | ACS median gross rent × `cpi_factor_to_base` |

Source: `https://api.bls.gov/publicAPI/v2/timeseries/data/`

## Building permits

Source: Census BPS annual Northeast place files  
`https://www2.census.gov/econ/bps/Place/Northeast%20Region/neYYYYa.txt`

| Variable | Definition |
| --- | --- |
| `bps_YYYY_units_1_imputed` | 1-unit permits, estimates with imputation |
| `bps_YYYY_units_2_imputed` | 2-unit permits, estimates with imputation |
| `bps_YYYY_units_3_4_imputed` | 3–4 unit permits, estimates with imputation |
| `bps_YYYY_units_5plus_imputed` | 5+ unit permits, estimates with imputation |
| `bps_YYYY_units_total_imputed` | Sum of the four imputed unit counts |
| `bps_YYYY_units_*_reported` | Reported-only counts |
| `bps_YYYY_months_reported` | Months of residential data reported, 0–12 |
| `permits_per_1k_units_YYYY` | Imputed total units / ACS housing units × 1,000 |

BPS offices are matched first by state + county + MCD FIPS. Four 2024 offices required a documented county-and-name match because the BPS MCD code differed from the 2024 TIGER GEOID: Agawam, Amherst Town, Franklin Town, and West Springfield.

## Growth measures

Growth rates compare the 2024 and 2019 ACS 5-year vintages after aligning seven municipalities whose county-subdivision FIPS codes changed: North Attleborough, Amesbury, Methuen, Greenfield, Amherst Town, Easthampton, and Watertown.

| Variable | Definition |
| --- | --- |
| `population_growth` | `(pop_2024 − pop_2019) / pop_2019` |
| `household_growth` | `(hh_2024 − hh_2019) / hh_2019` |
| `housing_stock_growth` | `(units_2024 − units_2019) / units_2019` |
| `real_rent_growth` | Change in CPI-adjusted median gross rent |

## Reliability flags

`CV = (MOE / 1.645) / estimate`

- `reliable`: CV ≤ 0.30
- `caution_cv_gt_0_30`: 0.30 < CV ≤ 0.40
- `unreliable_cv_gt_0_40`: CV > 0.40
- `missing`: estimate not published
