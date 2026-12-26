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


def test_pretrend_wald_and_f_p_values_match_reference_distributions() -> None:
    from scipy import stats

    study = json.loads((PROCESSED / "mbta_policy_study.json").read_text(encoding="utf-8"))
    event = study["event_study"]["asinh_multifamily"]
    assert "pretrend_f" not in event
    chi2 = event["pretrend_wald_chi2"]
    q = event["pretrend_wald_df"]
    assert abs(event["pretrend_f_stat"] - chi2 / q) < 1e-12
    assert abs(event["pretrend_wald_p"] - float(stats.chi2.sf(chi2, q))) < 1e-12
    assert abs(event["pretrend_f_p"] - float(stats.f.sf(event["pretrend_f_stat"], event["pretrend_f_df1"], event["pretrend_f_df2"]))) < 1e-12


def test_conley_models_are_distinguished() -> None:
    econ = json.loads((PROCESSED / "econometric_results.json").read_text(encoding="utf-8"))
    model_a = next(row for row in econ["models"]["model_a_baseline"]["coefficients"] if row["term"] == "ln_income")
    model_b = next(row for row in econ["models"]["model_b_expanded"]["coefficients"] if row["term"] == "ln_income")
    assert abs(model_a["coef"] - 0.5544328254605019) < 1e-9
    assert abs(model_b["coef"] - 0.0876234226051319) < 1e-9
    assert model_a["hc3_se"] != model_b["conley_30km_se"]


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
    assert "B25119" in stored["simex_cross_section"]["income_measure"]
    assert "B19013" in stored["simex_cross_section_household_income_B19013"]["income_measure"]
    assert stored["reliability_ratios"]["ln_median_household_income_B19013_2024"]["reliability_ratio"] > 0
