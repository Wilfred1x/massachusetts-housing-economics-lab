"""Smoke tests for stored econometric outputs."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = json.loads((ROOT / "data" / "processed" / "analysis_results.json").read_text(encoding="utf-8"))


def test_cross_section_has_hc3_and_positive_sample() -> None:
    model = ANALYSIS["cross_section"]["baseline_log_ols"]
    assert model["nobs"] >= 300
    assert model["cov_type"] == "HC3"
    terms = {row["term"] for row in model["coefficients"]}
    assert "ln_income" in terms
    income = next(row for row in model["coefficients"] if row["term"] == "ln_income")
    assert income["std_err"] > 0
    assert 0 <= income["p_value"] <= 1


def test_vif_diagnostics_present() -> None:
    vif = ANALYSIS["cross_section"]["baseline_log_ols"]["vif"]
    assert len(vif) >= 5
    assert all(row["vif"] is None or row["vif"] > 0 for row in vif)


def test_panel_first_difference_sample() -> None:
    panel = ANALYSIS["panel"]
    assert panel["n_municipalities"] >= 250
    assert panel["model"]["cov_type"] == "HC3"
    assert panel["limitations"]


def test_hypothesis_tests_have_p_values() -> None:
    tests = ANALYSIS["descriptives"]["hypothesis_tests"]
    assert 0 <= tests["rent_income_pearson"]["p_value"] <= 1
    assert tests["rent_income_pearson"]["n"] >= 300
