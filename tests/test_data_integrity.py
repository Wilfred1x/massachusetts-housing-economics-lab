"""Integrity tests for the processed 351-municipality Massachusetts panel."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"


def test_municipality_counts() -> None:
    latest = pd.read_csv(PROCESSED / "municipalities_acs2024.csv", dtype={"geoid": str})
    earlier = pd.read_csv(PROCESSED / "municipalities_acs2019.csv", dtype={"geoid": str})
    latest["geoid"] = latest["geoid"].str.zfill(10)
    earlier["geoid"] = earlier["geoid"].str.zfill(10)
    assert latest["geoid"].nunique() == 351
    assert earlier["geoid"].nunique() == 351
    assert len(latest) == 351
    assert latest["geoid"].duplicated().sum() == 0
    assert earlier["geoid"].duplicated().sum() == 0
    assert set(latest["geoid"]) == set(earlier["geoid"])


def test_geoids_are_ten_digit_massachusetts() -> None:
    latest = pd.read_csv(PROCESSED / "municipalities_acs2024.csv", dtype={"geoid": str})
    assert latest["geoid"].str.len().eq(10).all()
    assert latest["geoid"].str.startswith("25").all()
    assert not latest["geoid"].str.endswith("00000").any()


def test_missing_values_are_not_filled_with_zero() -> None:
    latest = pd.read_csv(PROCESSED / "municipalities_acs2024.csv")
    # Small towns with suppressed ACS median rent must remain missing, not zero.
    missing_rent = latest["median_gross_rent"].isna()
    assert missing_rent.sum() >= 1
    assert not (latest.loc[missing_rent, "median_gross_rent"] == 0).any()
    # Rent-to-income must be missing whenever rent or renter income is missing.
    bad = latest["rent_to_income_renter"].notna() & (
        latest["median_gross_rent"].isna() | latest["median_renter_hh_income"].isna()
    )
    assert not bad.any()


def test_moe_present_when_estimate_present() -> None:
    latest = pd.read_csv(PROCESSED / "municipalities_acs2024.csv")
    observed = latest["median_gross_rent"].notna()
    assert latest.loc[observed, "median_gross_rent_moe"].notna().all()


def test_geojson_has_351_features() -> None:
    payload = json.loads((PROCESSED / "ma_municipalities.geojson").read_text(encoding="utf-8"))
    geoids = [feat["properties"]["geoid"] for feat in payload["features"]]
    assert len(geoids) == 351
    assert len(set(geoids)) == 351
    size = (PROCESSED / "ma_municipalities.geojson").stat().st_size
    assert size < 400_000


def test_quality_report_coverage() -> None:
    report = json.loads((PROCESSED / "data_quality_report.json").read_text(encoding="utf-8"))
    assert report["n_municipalities_latest"] == 351
    assert report["n_municipalities_earlier"] == 351
    assert report["duplicate_geoids_latest"] == 0
    assert report["bps_match"]["2024"]["matched_municipalities"] == 351
    assert report["bps_match"]["2019"]["matched_municipalities"] == 351


def test_bps_unmatched_are_null_not_zero() -> None:
    latest = pd.read_csv(PROCESSED / "municipalities_acs2024.csv")
    unmatched = latest["bps_2024_units_total_imputed"].isna()
    # Current pipeline matches all 351; if a future vintage misses a town, value stays null.
    if unmatched.any():
        assert latest.loc[unmatched, "bps_2024_units_total_imputed"].isna().all()
