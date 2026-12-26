"""Missing-rent audit and machine-readable data dictionary."""

from __future__ import annotations

from typing import Any

import pandas as pd

from scripts.config import DATASET_VERSION, RETRIEVAL_DATE

CENSUS_RENT_JAM_NOTE = (
    "Census ACS 2024 5-year table B25064 published jam value -666666666 for median gross rent. "
    "The accompanying estimate annotation is '-' and the MOE jam value is -222222222 with annotation '**'. "
    "Census documentation states that -666666666 means the estimate could not be computed or is not available, "
    "commonly because of insufficient sample observations. The lab records the official jam values and does not "
    "impute a rent."
)


def missing_rent_audit(df: pd.DataFrame) -> dict[str, Any]:
    missing = df[df["median_gross_rent"].isna()].copy()
    rows = []
    for row in missing.itertuples(index=False):
        rows.append(
            {
                "geoid": str(row.geoid).zfill(10),
                "name": row.name,
                "county_name": row.county_name,
                "population": None if pd.isna(row.population) else float(row.population),
                "renter_occupied": None if pd.isna(row.renter_occupied) else float(row.renter_occupied),
                "acs_estimate_jam": -666666666,
                "acs_estimate_annotation": "-",
                "acs_moe_jam": -222222222,
                "acs_moe_annotation": "**",
                "reason": CENSUS_RENT_JAM_NOTE,
            }
        )
    rows = sorted(rows, key=lambda item: item["name"])
    return {
        "n_missing_median_gross_rent": len(rows),
        "acs_vintage": "2020-2024",
        "table": "B25064",
        "municipalities": rows,
        "note": CENSUS_RENT_JAM_NOTE,
    }


def build_data_dictionary() -> dict[str, Any]:
    variables = [
        ("median_gross_rent", "Median gross rent", "dollars per month", "U.S. Census Bureau", "B25064_001E", "https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b25064.dat"),
        ("median_hh_income", "Median household income", "dollars per year", "U.S. Census Bureau", "B19013_001E", "https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b19013.dat"),
        ("median_renter_hh_income", "Median renter household income", "dollars per year", "U.S. Census Bureau", "B25119_003E", "https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b25119.dat"),
        ("bachelors_or_higher_share", "Share of adults 25+ with bachelor's degree or higher", "share", "U.S. Census Bureau", "B15003_022E+B15003_023E+B15003_024E+B15003_025E / B15003_001E", "https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b15003.dat"),
        ("unemployment_rate", "Civilian unemployment rate", "share", "U.S. Census Bureau", "B23025_005E / B23025_003E", "https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b23025.dat"),
        ("median_year_structure_built", "Median year structure built", "year", "U.S. Census Bureau", "B25035_001E", "https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b25035.dat"),
        ("avg_household_size", "Average household size", "persons per household", "U.S. Census Bureau", "B25010_001E", "https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b25010.dat"),
        ("land_sq_miles", "Land area", "square miles", "U.S. Census Bureau", "ALAND", "https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_25_cousub_500k.zip"),
        ("population_density", "Population density", "persons per square mile", "U.S. Census Bureau", "B01003_001E / (ALAND / 2589988.110336)", "https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_25_cousub_500k.zip"),
        ("distance_to_boston_miles", "Geodesic distance from municipal centroid to Boston City Hall", "miles", "Derived from TIGER centroids", "Haversine(centroid, 42.3601, -71.0589)", "https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_25_cousub_500k.zip"),
        ("bps_2020_2024_units_total", "Sum of BPS imputed residential permit units, 2020-2024", "housing units", "U.S. Census Bureau", "BPS annual place files ne2020a-ne2024a", "https://www2.census.gov/econ/bps/Place/Northeast%20Region/"),
        ("permits_per_1k_beginning_stock", "2020-2024 permits per 1,000 beginning-period housing units", "permits per 1,000 units", "Derived", "bps_2020_2024_units_total / ACS 2019 B25001_001E * 1000", "https://www2.census.gov/econ/bps/Place/Northeast%20Region/"),
        ("median_gross_rent_cv", "Coefficient of variation for median gross rent", "ratio", "Derived from ACS MOE", " (B25064_001M / 1.645) / B25064_001E", "https://www.census.gov/programs-surveys/acs/technical-documentation.html"),
        ("mbta_category", "MBTA Communities Section 3A statutory category", "category", "Massachusetts EOHLC", "760 CMR 72 community category table, as of 2025-01-14", "https://www.mass.gov/doc/section-3a-regulations-community-categories-and-reqs/download"),
        ("bps_multifamily_units", "BPS imputed 5+ unit residential permits", "housing units", "U.S. Census Bureau", "BPS annual place files ne2015a-ne2024a", "https://www2.census.gov/econ/bps/Place/Northeast%20Region/"),
    ]
    return {
        "dataset_version": DATASET_VERSION,
        "retrieval_date": RETRIEVAL_DATE,
        "variables": [
            {
                "name": name,
                "label": label,
                "unit": unit,
                "source_agency": agency,
                "table_or_code": code,
                "source_url": url,
                "retrieval_date": RETRIEVAL_DATE,
                "dataset_version": DATASET_VERSION,
            }
            for name, label, unit, agency, code, url in variables
        ],
    }
