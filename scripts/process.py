"""Construct municipal indicators from ACS, BPS, and CPI inputs."""

from __future__ import annotations

from typing import Any

import pandas as pd

from scripts.config import COUNTY_NAMES, CPI_BASE_YEAR
from scripts.utils import census_reliability_class, moe_cv, reliability_flag, safe_div


def _col(df: pd.DataFrame, name: str) -> pd.Series:
    if name not in df.columns:
        return pd.Series([None] * len(df), index=df.index)
    return df[name]


def build_acs_indicators(acs: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame({"geoid": acs["geoid"], "acs_year": acs["acs_year"]})
    if "acs_name" in acs.columns:
        out["acs_name"] = acs["acs_name"]

    out["median_gross_rent"] = _col(acs, "B25064_001E")
    out["median_gross_rent_moe"] = _col(acs, "B25064_001M")
    out["median_hh_income"] = _col(acs, "B19013_001E")
    out["median_hh_income_moe"] = _col(acs, "B19013_001M")
    out["median_renter_hh_income"] = _col(acs, "B25119_003E")
    out["median_renter_hh_income_moe"] = _col(acs, "B25119_003M")
    out["population"] = _col(acs, "B01003_001E")
    out["population_moe"] = _col(acs, "B01003_001M")
    out["households"] = _col(acs, "B11001_001E")
    out["households_moe"] = _col(acs, "B11001_001M")
    out["housing_units"] = _col(acs, "B25001_001E")
    out["housing_units_moe"] = _col(acs, "B25001_001M")
    out["occupied_units"] = _col(acs, "B25003_001E")
    out["occupied_units_moe"] = _col(acs, "B25003_001M")
    out["owner_occupied"] = _col(acs, "B25003_002E")
    out["owner_occupied_moe"] = _col(acs, "B25003_002M")
    out["renter_occupied"] = _col(acs, "B25003_003E")
    out["renter_occupied_moe"] = _col(acs, "B25003_003M")
    out["vacant_units"] = _col(acs, "B25004_001E")
    out["vacant_for_rent"] = _col(acs, "B25004_002E")
    out["vacant_for_rent_moe"] = _col(acs, "B25004_002M")
    out["rented_not_occupied"] = _col(acs, "B25004_003E")
    out["rented_not_occupied_moe"] = _col(acs, "B25004_003M")
    out["edu_universe_25plus"] = _col(acs, "B15003_001E")
    out["edu_universe_25plus_moe"] = _col(acs, "B15003_001M")
    bachelor = _col(acs, "B15003_022E")
    master = _col(acs, "B15003_023E")
    professional = _col(acs, "B15003_024E")
    doctorate = _col(acs, "B15003_025E")
    edu_missing = bachelor.isna() | master.isna() | professional.isna() | doctorate.isna()
    out["bachelors_or_higher_count"] = (bachelor + master + professional + doctorate).mask(edu_missing)
    out["median_year_structure_built"] = _col(acs, "B25035_001E")
    out["median_year_structure_built_moe"] = _col(acs, "B25035_001M")
    out["avg_household_size"] = _col(acs, "B25010_001E")
    out["avg_household_size_moe"] = _col(acs, "B25010_001M")
    out["civilian_labor_force"] = _col(acs, "B23025_003E")
    out["civilian_labor_force_moe"] = _col(acs, "B23025_003M")
    out["unemployed"] = _col(acs, "B23025_005E")
    out["unemployed_moe"] = _col(acs, "B23025_005M")

    out["rent_burden_universe"] = _col(acs, "B25070_001E")
    out["rent_burden_universe_moe"] = _col(acs, "B25070_001M")
    out["rent_burden_not_computed"] = _col(acs, "B25070_011E")
    out["rent_burden_not_computed_moe"] = _col(acs, "B25070_011M")
    burden_30 = (
        _col(acs, "B25070_007E").fillna(0)
        + _col(acs, "B25070_008E").fillna(0)
        + _col(acs, "B25070_009E").fillna(0)
        + _col(acs, "B25070_010E").fillna(0)
    )
    # If any component is missing, keep the sum missing rather than treating NA as 0.
    components_30 = [
        _col(acs, "B25070_007E"),
        _col(acs, "B25070_008E"),
        _col(acs, "B25070_009E"),
        _col(acs, "B25070_010E"),
    ]
    missing_30 = components_30[0].isna()
    for series in components_30[1:]:
        missing_30 = missing_30 | series.isna()
    burden_30 = burden_30.mask(missing_30)
    severe = _col(acs, "B25070_010E")
    computed = out["rent_burden_universe"] - out["rent_burden_not_computed"]
    computed = computed.mask(out["rent_burden_universe"].isna() | out["rent_burden_not_computed"].isna())
    out["rent_burden_computed_universe"] = computed
    out["rent_burden_30_count"] = burden_30
    out["severe_rent_burden_50_count"] = severe

    records = []
    for row in out.to_dict(orient="records"):
        row["homeownership_rate"] = safe_div(row["owner_occupied"], row["occupied_units"])
        row["renter_share"] = safe_div(row["renter_occupied"], row["occupied_units"])
        rental_stock = None
        if (
            row["renter_occupied"] is not None
            and row["vacant_for_rent"] is not None
            and row["rented_not_occupied"] is not None
        ):
            rental_stock = (
                row["renter_occupied"] + row["vacant_for_rent"] + row["rented_not_occupied"]
            )
        row["rental_stock"] = rental_stock
        row["rental_vacancy_rate"] = safe_div(row["vacant_for_rent"], rental_stock)
        row["rent_burden_30_rate"] = safe_div(
            row["rent_burden_30_count"], row["rent_burden_computed_universe"]
        )
        row["severe_rent_burden_50_rate"] = safe_div(
            row["severe_rent_burden_50_count"], row["rent_burden_computed_universe"]
        )
        annual_rent = None if row["median_gross_rent"] is None else row["median_gross_rent"] * 12
        row["rent_to_income_renter"] = safe_div(annual_rent, row["median_renter_hh_income"])
        row["rent_to_income_all_hh"] = safe_div(annual_rent, row["median_hh_income"])
        row["median_gross_rent_cv"] = moe_cv(row["median_gross_rent"], row["median_gross_rent_moe"])
        row["median_gross_rent_reliability"] = reliability_flag(
            row["median_gross_rent"], row["median_gross_rent_moe"]
        )
        row["median_hh_income_cv"] = moe_cv(row["median_hh_income"], row["median_hh_income_moe"])
        row["median_hh_income_reliability"] = reliability_flag(
            row["median_hh_income"], row["median_hh_income_moe"]
        )
        row["bachelors_or_higher_share"] = safe_div(
            row["bachelors_or_higher_count"], row["edu_universe_25plus"]
        )
        row["unemployment_rate"] = safe_div(row["unemployed"], row["civilian_labor_force"])
        row["housing_age_2024"] = (
            None
            if row["median_year_structure_built"] is None
            else 2024 - float(row["median_year_structure_built"])
        )
        for estimate_col, moe_col, prefix in [
            ("median_gross_rent", "median_gross_rent_moe", "median_gross_rent"),
            ("median_hh_income", "median_hh_income_moe", "median_hh_income"),
            ("median_renter_hh_income", "median_renter_hh_income_moe", "median_renter_hh_income"),
            ("population", "population_moe", "population"),
            ("bachelors_or_higher_count", "edu_universe_25plus_moe", "education"),
            ("unemployed", "unemployed_moe", "unemployed"),
            ("median_year_structure_built", "median_year_structure_built_moe", "median_year_structure_built"),
            ("avg_household_size", "avg_household_size_moe", "avg_household_size"),
        ]:
            row[f"{prefix}_se"] = (
                None
                if row.get(moe_col) is None
                else float(row[moe_col]) / 1.645
            )
            row[f"{prefix}_cv"] = moe_cv(row.get(estimate_col), row.get(moe_col))
            row[f"{prefix}_cv_class"] = census_reliability_class(row.get(estimate_col), row.get(moe_col))
        records.append(row)
    return pd.DataFrame.from_records(records)


def attach_real_rents(df: pd.DataFrame, cpi: dict[int, float], year: int) -> pd.DataFrame:
    """Convert ACS dollar rents, already in `year` dollars, into CPI_BASE_YEAR dollars."""
    out = df.copy()
    if year not in cpi or CPI_BASE_YEAR not in cpi:
        out["median_gross_rent_real"] = None
        out["cpi_factor_to_base"] = None
        return out
    factor = cpi[CPI_BASE_YEAR] / cpi[year]
    out["cpi_factor_to_base"] = factor
    out["median_gross_rent_real"] = out["median_gross_rent"].apply(
        lambda v: None if v is None or pd.isna(v) else float(v) * factor
    )
    out["median_hh_income_real"] = out["median_hh_income"].apply(
        lambda v: None if v is None or pd.isna(v) else float(v) * factor
    )
    return out


def attach_geography(df: pd.DataFrame, geo_attrs: pd.DataFrame) -> pd.DataFrame:
    attrs = geo_attrs.copy()
    attrs["county_name"] = attrs["county_fips"].map(COUNTY_NAMES)
    return df.merge(attrs, on="geoid", how="left")


def attach_bps(df: pd.DataFrame, bps_matched: pd.DataFrame, year: int) -> pd.DataFrame:
    cols = [
        "geoid",
        "match_method",
        "months_reported",
        "units_1_imputed",
        "units_2_imputed",
        "units_3_4_imputed",
        "units_5plus_imputed",
        "units_total_imputed",
        "units_1_reported",
        "units_2_reported",
        "units_3_4_reported",
        "units_5plus_reported",
        "units_total_reported",
        "bps_name",
        "geoid_mcd",
    ]
    piece = bps_matched[cols].copy()
    rename = {c: f"bps_{year}_{c}" if c != "geoid" else c for c in piece.columns}
    piece = piece.rename(columns=rename)
    out = df.merge(piece, on="geoid", how="left")
    units = out[f"bps_{year}_units_total_imputed"]
    housing = out["housing_units"]
    permits_per_1k = []
    for u, h in zip(units, housing, strict=False):
        if u is None or h is None or pd.isna(u) or pd.isna(h) or h == 0:
            permits_per_1k.append(None)
        else:
            permits_per_1k.append(float(u) / float(h) * 1000.0)
    out[f"permits_per_1k_units_{year}"] = permits_per_1k
    return out


def add_growth(latest: pd.DataFrame, earlier: pd.DataFrame) -> pd.DataFrame:
    keep = [
        "geoid",
        "population",
        "households",
        "housing_units",
        "median_gross_rent",
        "median_gross_rent_real",
        "median_hh_income",
        "median_hh_income_real",
        "rental_vacancy_rate",
        "renter_share",
        "rent_burden_30_rate",
    ]
    prev = earlier[keep].rename(columns={c: f"{c}_earlier" for c in keep if c != "geoid"})
    out = latest.merge(prev, on="geoid", how="left")

    def growth(new: Any, old: Any) -> float | None:
        if new is None or old is None or pd.isna(new) or pd.isna(old) or old == 0:
            return None
        return (float(new) - float(old)) / float(old)

    out["population_growth"] = [
        growth(a, b) for a, b in zip(out["population"], out["population_earlier"], strict=False)
    ]
    out["household_growth"] = [
        growth(a, b) for a, b in zip(out["households"], out["households_earlier"], strict=False)
    ]
    out["housing_stock_growth"] = [
        growth(a, b) for a, b in zip(out["housing_units"], out["housing_units_earlier"], strict=False)
    ]
    out["real_rent_growth"] = [
        growth(a, b)
        for a, b in zip(out["median_gross_rent_real"], out["median_gross_rent_real_earlier"], strict=False)
    ]
    out["real_income_growth"] = [
        growth(a, b)
        for a, b in zip(out["median_hh_income_real"], out["median_hh_income_real_earlier"], strict=False)
    ]
    return out
