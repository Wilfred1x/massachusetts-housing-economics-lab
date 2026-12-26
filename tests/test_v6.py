"""v6 integrity, spatial, solver, and Monte Carlo tests."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from scripts.spatial import build_queen_weights, global_moran
from scripts.uncertainty import analytical_numerical_gap, monte_carlo

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"


def test_missing_rent_audit_lists_eighteen_towns() -> None:
    audit = json.loads((PROCESSED / "missing_rent_audit.json").read_text(encoding="utf-8"))
    assert audit["n_missing_median_gross_rent"] == 18
    assert len(audit["municipalities"]) == 18
    assert all(row["population"] is not None for row in audit["municipalities"])


def test_cv_flags_and_new_variables_cover_351() -> None:
    latest = pd.read_csv(PROCESSED / "municipalities_acs2024.csv")
    assert len(latest) == 351
    assert latest["median_gross_rent_cv_class"].notna().all()
    assert latest["bachelors_or_higher_share"].notna().sum() > 300
    assert latest["distance_to_boston_miles"].notna().all()
    assert latest["population_density"].notna().all()
    assert latest["bps_2020_2024_units_total"].notna().all()


def test_data_dictionary_json_exists() -> None:
    payload = json.loads((PROCESSED / "data_dictionary.json").read_text(encoding="utf-8"))
    assert payload["variables"]
    assert all("source_url" in row and "table_or_code" in row for row in payload["variables"])


def test_spatial_weights_and_moran() -> None:
    latest = pd.read_csv(PROCESSED / "municipalities_acs2024.csv", dtype={"geoid": str})
    sample = latest.dropna(subset=["median_gross_rent"])
    geoids = sample["geoid"].str.zfill(10).tolist()
    weights = build_queen_weights(PROCESSED / "ma_municipalities.geojson", geoids)
    assert weights["W"].shape == (len(geoids), len(geoids))
    import numpy as np

    values = np.log(sample["median_gross_rent"].to_numpy(dtype=float))
    moran = global_moran(values, weights["W"], permutations=99, seed=42)
    assert moran["I"] > 0
    stored = json.loads((PROCESSED / "spatial_results.json").read_text(encoding="utf-8"))
    assert stored["sar"]["rho"] is not None
    assert stored["sem"]["lambda"] is not None


def test_analytical_numerical_gap_below_tolerance() -> None:
    gap = analytical_numerical_gap(1762, 1043884, -0.67, 0.86)
    assert gap["isoelastic_price_gap"] < 1e-9
    assert gap["linear_price_gap"] < 1e-9


def test_monte_carlo_is_reproducible() -> None:
    a = monte_carlo(1762, 1043884, draws=200, seed=42)
    b = monte_carlo(1762, 1043884, draws=200, seed=42)
    assert a["price"]["p50"] == b["price"]["p50"]
