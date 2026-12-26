"""Automated data-quality report for the 351-municipality panel."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from scripts.config import N_MUNICIPALITIES

INDICATORS = [
    "median_gross_rent",
    "median_hh_income",
    "median_renter_hh_income",
    "population",
    "households",
    "housing_units",
    "occupied_units",
    "owner_occupied",
    "renter_occupied",
    "rental_vacancy_rate",
    "homeownership_rate",
    "renter_share",
    "rent_burden_30_rate",
    "severe_rent_burden_50_rate",
    "rent_to_income_renter",
    "median_gross_rent_real",
]


def _iqr_flags(series: pd.Series) -> list[str]:
    clean = series.dropna()
    if clean.empty:
        return []
    q1 = float(clean.quantile(0.25))
    q3 = float(clean.quantile(0.75))
    iqr = q3 - q1
    lo = q1 - 1.5 * iqr
    hi = q3 + 1.5 * iqr
    return series.index[series.notna() & ((series < lo) | (series > hi))].tolist()


def _z_flags(series: pd.Series, threshold: float = 3.0) -> list[str]:
    clean = series.dropna()
    if len(clean) < 3:
        return []
    mu = float(clean.mean())
    sd = float(clean.std(ddof=1))
    if sd == 0:
        return []
    z = (series - mu) / sd
    return series.index[z.abs() > threshold].tolist()


def build_quality_report(
    latest: pd.DataFrame,
    earlier: pd.DataFrame,
    geo_count: int,
    bps_reports: dict[str, Any],
    acs_sources: dict[str, Any],
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    latest = latest.set_index("geoid", drop=False)
    earlier = earlier.set_index("geoid", drop=False)
    missing_latest = {col: int(latest[col].isna().sum()) for col in INDICATORS if col in latest}
    missing_earlier = {col: int(earlier[col].isna().sum()) for col in INDICATORS if col in earlier}

    outlier_iqr = {}
    outlier_z = {}
    for col in [
        "median_gross_rent",
        "median_hh_income",
        "rent_to_income_renter",
        "rental_vacancy_rate",
        "rent_burden_30_rate",
    ]:
        if col in latest:
            outlier_iqr[col] = _iqr_flags(latest[col])
            outlier_z[col] = _z_flags(latest[col])

    reliability = {}
    if "median_gross_rent_reliability" in latest:
        reliability["median_gross_rent"] = (
            latest["median_gross_rent_reliability"].value_counts(dropna=False).to_dict()
        )
    if "median_hh_income_reliability" in latest:
        reliability["median_hh_income"] = (
            latest["median_hh_income_reliability"].value_counts(dropna=False).to_dict()
        )

    report = {
        "n_municipalities_expected": N_MUNICIPALITIES,
        "n_municipalities_latest": int(latest["geoid"].nunique()),
        "n_municipalities_earlier": int(earlier["geoid"].nunique()),
        "n_geojson_features": geo_count,
        "duplicate_geoids_latest": int(latest["geoid"].duplicated().sum()),
        "duplicate_geoids_earlier": int(earlier["geoid"].duplicated().sum()),
        "missing_latest": missing_latest,
        "missing_earlier": missing_earlier,
        "outlier_iqr_geoids": {k: [str(x) for x in v] for k, v in outlier_iqr.items()},
        "outlier_zscore_geoids": {k: [str(x) for x in v] for k, v in outlier_z.items()},
        "moe_reliability_counts": reliability,
        "bps_match": bps_reports,
        "acs_sources": acs_sources,
        "notes": [
            "Missing ACS estimates remain null; jam values such as -666666666 are treated as missing.",
            "IQR outliers use 1.5*IQR fences; z-score outliers use |z| > 3.",
            "ACS MOE reliability uses CV = (MOE/1.645)/estimate; CV > 0.30 caution, CV > 0.40 unreliable.",
            "BPS name matches are used only when FIPS MCD codes disagree with TIGER GEOIDs.",
        ],
    }
    if extra:
        report.update(extra)
    # Convert numpy ints in nested dicts
    def conv(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {str(k): conv(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [conv(v) for v in obj]
        if isinstance(obj, (np.integer,)):
            return int(obj)
        if isinstance(obj, (np.floating,)):
            return float(obj)
        return obj

    return conv(report)
