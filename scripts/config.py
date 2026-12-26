"""Project-wide constants for the Massachusetts Housing Economics Lab pipeline."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
WEB_SRC_DATA = ROOT / "web-react" / "src" / "data"
WEB_PUBLIC_DATA = ROOT / "web-react" / "public" / "data"
NOTEBOOKS_DIR = ROOT / "notebooks"

STATE_FIPS = "25"
N_MUNICIPALITIES = 351

# Latest ACS 5-year vintage available as of pipeline construction (2024 = 2020-2024).
# ACS 2025 5-year estimates were not published; 2025 1-year ACS does not cover all 351 towns.
ACS_LATEST_YEAR = 2024
# Non-overlapping earlier vintage: 2015-2019 ACS 5-year.
ACS_EARLIER_YEAR = 2019

ACS_TABLES = [
    "B25064",  # Median gross rent
    "B19013",  # Median household income
    "B25119",  # Median household income by tenure
    "B25070",  # Gross rent as a percentage of household income
    "B25001",  # Total housing units
    "B25003",  # Tenure
    "B25004",  # Vacancy status
    "B01003",  # Total population
    "B11001",  # Households
    "B15003",  # Educational attainment
    "B23025",  # Employment status
    "B25035",  # Median year structure built
    "B25010",  # Average household size
]

# Census ACS jam / annotation values treated as missing.
ACS_JAM_VALUES = {
    -666666666,
    -999999999,
    -888888888,
    -222222222,
    -333333333,
    -555555555,
    -666666666.0,
    -999999999.0,
    -888888888.0,
    -222222222.0,
    -333333333.0,
    -555555555.0,
}

BPS_LATEST_YEAR = 2025
BPS_ACS_ALIGNED_YEAR = 2024
BPS_EARLIER_YEAR = 2019
BPS_ACS_WINDOW_YEARS = (2020, 2021, 2022, 2023, 2024)
BOSTON_CITY_HALL = (42.3601, -71.0589)
SQ_METERS_PER_SQ_MILE = 2589988.110336
RETRIEVAL_DATE = "2026-12-26"
DATASET_VERSION = "6.0.0-dev"
BPS_BASE_URL = "https://www2.census.gov/econ/bps/Place/Northeast%20Region/"

TIGER_YEAR = 2024
TIGER_URL = (
    "https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_25_cousub_500k.zip"
)

# BLS CPI-U, U.S. city average, all items, not seasonally adjusted.
CPI_SERIES_ID = "CUUR0000SA0"
CPI_BASE_YEAR = 2024

USER_AGENT = (
    "MassachusettsHousingEconomicsLab/1.0 "
    "(academic research; Wilfred Assolloh; wilfredassolloh@gmail.com)"
)

COUNTY_NAMES = {
    "001": "Barnstable County",
    "003": "Berkshire County",
    "005": "Bristol County",
    "007": "Dukes County",
    "009": "Essex County",
    "011": "Franklin County",
    "013": "Hampden County",
    "015": "Hampshire County",
    "017": "Middlesex County",
    "019": "Nantucket County",
    "021": "Norfolk County",
    "023": "Plymouth County",
    "025": "Suffolk County",
    "027": "Worcester County",
}

# Saiz (2010, QJE) Table VI supply elasticities for Massachusetts-related metros.
SAIZ_2010_ELASTICITIES = {
    "Boston-Worcester-Lawrence-Lowell-Brockton, MA-NH": 0.86,
    "Springfield, MA": 1.52,
}

# Default hypothetical simulator benchmarks (not estimated from this municipal panel).
DEFAULT_SUPPLY_ELASTICITY = 0.86  # Saiz 2010, Boston metro
DEFAULT_DEMAND_ELASTICITY = -0.67  # Albouy, Ehrlich, Liu 2016 preferred uncompensated elasticity
DEFAULT_TARGET_RENT_BURDEN = 0.30
