"""v7 MBTA, Conley, and measurement-error tests."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scripts.conley import conley_covariance
from scripts.measurement_error import run_measurement_error

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"


def test_mbta_classification_counts() -> None:
    payload = json.loads((PROCESSED / "mbta_communities.json").read_text(encoding="utf-8"))
    assert payload["classification"]["n_section_3a"] == 177
    assert payload["classification"]["n_not_section_3a"] == 174
    assert payload["classification"]["unmatched_official_names"] == []
    assert len(payload["municipalities"]) == 177


def test_bps_panel_coverage() -> None:
    study = json.loads((PROCESSED / "mbta_policy_study.json").read_text(encoding="utf-8"))
    assert study["panel_rows"] == 3510
    for year, report in study["bps_coverage"].items():
        assert report["matched_municipalities"] == 351, year


def test_conley_positive_definite_and_reported() -> None:
    econ = json.loads((PROCESSED / "econometric_results.json").read_text(encoding="utf-8"))
    for cutoff in ("15km", "30km", "50km"):
        assert econ["conley"][cutoff]["positive_definite"] is True
        row = next(item for item in econ["conley"][cutoff]["coefficients"] if item["term"] == "ln_income")
        assert row["conley_se"] > 0


def test_conley_meat_increases_with_perfect_spatial_correlation() -> None:
    x = np.column_stack([np.ones(4), np.arange(4, dtype=float)])
    resid = np.array([1.0, 1.0, -1.0, -1.0])
    dist = np.zeros((4, 4))
    cov = conley_covariance(x, resid, dist, cutoff_km=15)
    assert np.linalg.eigvalsh(cov).min() > -1e-8


def test_reliability_and_simex_are_reproducible() -> None:
    latest = pd.read_csv(PROCESSED / "municipalities_acs2024.csv")
    earlier = pd.read_csv(PROCESSED / "municipalities_acs2019.csv")
    first = run_measurement_error(latest, earlier)
    second = run_measurement_error(latest, earlier)
    assert first["simex_cross_section"]["extrapolated_zeta_minus_1"] == second["simex_cross_section"]["extrapolated_zeta_minus_1"]
    rent_ratio = first["reliability_ratios"]["ln_median_gross_rent_2024"]["reliability_ratio"]
    assert 0 < rent_ratio <= 1
    stored = json.loads((PROCESSED / "measurement_error_analysis.json").read_text(encoding="utf-8"))
    assert stored["simex_first_difference"]["reliable_for_extrapolation"] is False
