"""End-to-end reproducible pipeline for the Massachusetts Housing Economics Lab."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.analysis import run_cross_section, run_descriptives, run_panel
from scripts.audit import build_data_dictionary, missing_rent_audit
from scripts.config import (
    ACS_EARLIER_YEAR,
    ACS_LATEST_YEAR,
    BPS_ACS_ALIGNED_YEAR,
    BPS_ACS_WINDOW_YEARS,
    BPS_EARLIER_YEAR,
    BPS_LATEST_YEAR,
    CPI_BASE_YEAR,
    CPI_SERIES_ID,
    DEFAULT_DEMAND_ELASTICITY,
    DEFAULT_SUPPLY_ELASTICITY,
    N_MUNICIPALITIES,
    PROCESSED_DIR,
    WEB_PUBLIC_DATA,
    WEB_SRC_DATA,
)
from scripts.equilibrium import (
    affordability_rent_ceiling,
    required_supply_shift_for_rent_cut,
    simulate_scenario,
)
from scripts.fetch_acs import fetch_acs_year, fetch_state_benchmarks
from scripts.fetch_bps import fetch_bps_year, match_bps_to_municipalities
from scripts.fetch_cpi import fetch_cpi_annual
from scripts.fetch_geo import fetch_geojson
from scripts.geo_metrics import attach_geo_metrics, municipal_geo_metrics
from scripts.process import (
    add_growth,
    attach_bps,
    attach_geography,
    attach_real_rents,
    build_acs_indicators,
)
from scripts.quality import build_quality_report
from scripts.sensitivity import (
    elasticity_heatmap,
    extreme_value_checks,
    known_answer_isoelastic,
    known_answer_linear,
    scenario_band,
)
from scripts.spatial import run_spatial_analysis
from scripts.uncertainty import (
    analytical_numerical_gap,
    comparative_statics,
    monte_carlo,
    rent_ceiling_welfare,
)
from scripts.utils import ensure_dirs, normalize_muni_name, records_from_frame
from scripts.v6_analysis import run_core_suite, run_robustness


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _geo_attributes(geojson_path: Path) -> pd.DataFrame:
    payload = json.loads(geojson_path.read_text(encoding="utf-8"))
    rows = []
    for feat in payload["features"]:
        props = feat["properties"]
        rows.append(
            {
                "geoid": props["geoid"],
                "name": props["name"],
                "namelsad": props["namelsad"],
                "county_fips": str(props["county_fips"]).zfill(3),
                "county_name": props.get("county_name"),
                "aland": props.get("aland"),
                "awater": props.get("awater"),
            }
        )
    frame = pd.DataFrame(rows)
    if len(frame) != N_MUNICIPALITIES:
        raise RuntimeError("GeoJSON does not contain 351 municipalities")
    return frame


def crosswalk_earlier_to_latest(
    earlier_raw: pd.DataFrame, latest_attrs: pd.DataFrame
) -> tuple[pd.DataFrame, list[dict]]:
    """Align earlier-vintage GEOIDs to the latest TIGER municipality GEOIDs.

    A handful of Massachusetts county-subdivision FIPS codes changed between the
    2019 and 2024 ACS vintages. Matching is first by GEOID, then by county plus
    normalized municipality name. Unmatched rows stay unmatched and are reported.
    """
    latest = latest_attrs[["geoid", "name", "county_fips"]].copy()
    latest["name_norm"] = latest["name"].map(normalize_muni_name)
    latest_ids = set(latest["geoid"])

    work = earlier_raw.copy()
    work["county_fips"] = work["geoid"].str[2:5]
    if "acs_name" in work.columns:
        work["name_guess"] = work["acs_name"].fillna("").map(lambda s: str(s).split(",")[0])
    else:
        work["name_guess"] = ""
    work["name_norm"] = work["name_guess"].map(normalize_muni_name)

    crosswalk_rows: list[dict] = []
    new_geoids = []
    for row in work.itertuples(index=False):
        if row.geoid in latest_ids:
            new_geoids.append(row.geoid)
            continue
        candidates = latest[
            (latest["county_fips"] == row.county_fips) & (latest["name_norm"] == row.name_norm)
        ]
        if len(candidates) == 1:
            mapped = candidates.iloc[0]["geoid"]
            new_geoids.append(mapped)
            crosswalk_rows.append(
                {
                    "earlier_geoid": row.geoid,
                    "latest_geoid": mapped,
                    "name": candidates.iloc[0]["name"],
                    "county_fips": row.county_fips,
                    "method": "county_normalized_name",
                }
            )
        else:
            new_geoids.append(row.geoid)
            crosswalk_rows.append(
                {
                    "earlier_geoid": row.geoid,
                    "latest_geoid": None,
                    "name": row.name_guess,
                    "county_fips": row.county_fips,
                    "method": "unmatched",
                }
            )
    work["geoid_original"] = work["geoid"]
    work["geoid"] = new_geoids
    return work, crosswalk_rows


def _headline(latest: pd.DataFrame, state: dict) -> dict:
    rent = pd.to_numeric(latest["median_gross_rent"], errors="coerce")
    burden = pd.to_numeric(latest["rent_burden_30_rate"], errors="coerce")
    rti = pd.to_numeric(latest["rent_to_income_renter"], errors="coerce")
    return {
        "n_municipalities": int(latest["geoid"].nunique()),
        "acs_latest_year": ACS_LATEST_YEAR,
        "acs_earlier_year": ACS_EARLIER_YEAR,
        "state_median_gross_rent": state.get("B25064_001E"),
        "state_median_gross_rent_moe": state.get("B25064_001M"),
        "state_median_hh_income": state.get("B19013_001E"),
        "state_median_hh_income_moe": state.get("B19013_001M"),
        "state_median_renter_hh_income": state.get("B25119_003E"),
        "state_population": state.get("B01003_001E"),
        "state_households": state.get("B11001_001E"),
        "municipal_unweighted_median_rent": None if rent.dropna().empty else float(rent.median()),
        "municipal_unweighted_median_rent_to_income": None if rti.dropna().empty else float(rti.median()),
        "municipal_unweighted_median_rent_burden_30": None
        if burden.dropna().empty
        else float(burden.median()),
        "municipalities_missing_median_rent": int(rent.isna().sum()),
        "municipalities_missing_median_income": int(
            pd.to_numeric(latest["median_hh_income"], errors="coerce").isna().sum()
        ),
    }


def main() -> None:
    ensure_dirs()
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    WEB_SRC_DATA.mkdir(parents=True, exist_ok=True)
    WEB_PUBLIC_DATA.mkdir(parents=True, exist_ok=True)

    print("Fetching TIGER GeoJSON...")
    geo_path = fetch_geojson()
    geo_attrs = _geo_attributes(geo_path)

    print("Fetching BLS CPI-U annual averages...")
    cpi_payload = fetch_cpi_annual(2015, 2025)
    cpi = cpi_payload["annual_averages"]

    print(f"Fetching ACS {ACS_LATEST_YEAR}...")
    acs_latest_raw, sources_latest = fetch_acs_year(ACS_LATEST_YEAR)
    print(f"Fetching ACS {ACS_EARLIER_YEAR}...")
    acs_earlier_raw, sources_earlier = fetch_acs_year(ACS_EARLIER_YEAR)
    state_latest = fetch_state_benchmarks(ACS_LATEST_YEAR)
    state_earlier = fetch_state_benchmarks(ACS_EARLIER_YEAR)

    acs_earlier_raw, geoid_crosswalk = crosswalk_earlier_to_latest(acs_earlier_raw, geo_attrs)
    unmatched_crosswalk = [row for row in geoid_crosswalk if row["method"] == "unmatched"]
    if unmatched_crosswalk:
        raise RuntimeError(f"Could not crosswalk earlier GEOIDs: {unmatched_crosswalk}")

    latest = build_acs_indicators(acs_latest_raw)
    earlier = build_acs_indicators(acs_earlier_raw)
    latest = attach_geography(latest, geo_attrs)
    earlier = attach_geography(earlier, geo_attrs)
    latest = attach_real_rents(latest, cpi, ACS_LATEST_YEAR)
    earlier = attach_real_rents(earlier, cpi, ACS_EARLIER_YEAR)

    print("Fetching BPS annual place files...")
    bps_reports = {}
    for year, _target_name in [
        (BPS_LATEST_YEAR, "latest"),
        (BPS_ACS_ALIGNED_YEAR, "aligned"),
        (BPS_EARLIER_YEAR, "earlier"),
    ]:
        bps = fetch_bps_year(year)
        matched, report = match_bps_to_municipalities(bps, geo_attrs)
        bps_reports[str(year)] = report
        latest = attach_bps(latest, matched, year)
        earlier = attach_bps(earlier, matched, year)
        print(f"  BPS {year}: matched {report['matched_municipalities']} / {N_MUNICIPALITIES}")

    print("Fetching BPS files for the 2020-2024 ACS window...")
    window_units = None
    for year in BPS_ACS_WINDOW_YEARS:
        bps = fetch_bps_year(year)
        matched, report = match_bps_to_municipalities(bps, geo_attrs)
        bps_reports[str(year)] = report
        col = f"bps_window_{year}_units"
        piece = matched[["geoid", "units_total_imputed"]].rename(columns={"units_total_imputed": col})
        latest = latest.merge(piece, on="geoid", how="left")
        vals = pd.to_numeric(latest[col], errors="coerce")
        window_units = vals if window_units is None else window_units.add(vals, fill_value=np.nan)
        # If any year is missing, keep the sum missing rather than treating NA as zero.
        if window_units is not None:
            missing_year = vals.isna()
            window_units = window_units.mask(missing_year | window_units.isna())
    latest["bps_2020_2024_units_total"] = window_units

    latest = add_growth(latest, earlier)
    latest = attach_geo_metrics(latest, municipal_geo_metrics(geo_path))
    beginning = pd.to_numeric(latest["housing_units_earlier"], errors="coerce")
    permits = pd.to_numeric(latest["bps_2020_2024_units_total"], errors="coerce")
    latest["permits_per_1k_beginning_stock"] = [
        None if pd.isna(p) or pd.isna(h) or h == 0 else float(p) / float(h) * 1000.0
        for p, h in zip(permits, beginning, strict=False)
    ]

    latest.to_csv(PROCESSED_DIR / "municipalities_acs2024.csv", index=False)
    earlier.to_csv(PROCESSED_DIR / "municipalities_acs2019.csv", index=False)
    latest.to_json(PROCESSED_DIR / "municipalities_acs2024.json", orient="records", indent=2)
    earlier.to_json(PROCESSED_DIR / "municipalities_acs2019.json", orient="records", indent=2)

    print("Running descriptive and econometric analysis...")
    descriptives = run_descriptives(latest)
    cross_section = run_cross_section(latest)
    panel = run_panel(
        latest,
        earlier,
        bps_latest="permits_per_1k_units_2024",
        bps_earlier="permits_per_1k_units_2019",
    )
    print("Running expanded econometric suite, robustness lab, and spatial models...")
    core_suite = run_core_suite(latest)
    robustness = run_robustness(latest, latest, earlier)
    spatial = run_spatial_analysis(latest, geo_path)
    lisa_map = {row["geoid"]: row for row in spatial["lisa"]}
    latest["lisa_cluster"] = latest["geoid"].astype(str).str.zfill(10).map(
        lambda g: None if g not in lisa_map else lisa_map[g]["cluster"]
    )
    latest["lisa_local_I"] = latest["geoid"].astype(str).str.zfill(10).map(
        lambda g: None if g not in lisa_map else lisa_map[g]["local_I"]
    )
    # baseline residual for mapping: merge from diagnostics is sample-limited; compute simple residual later if needed
    audit = missing_rent_audit(latest)
    dictionary = build_data_dictionary()
    _write_json(PROCESSED_DIR / "missing_rent_audit.json", audit)
    _write_json(PROCESSED_DIR / "data_dictionary.json", dictionary)
    _write_json(PROCESSED_DIR / "robustness_suite.json", robustness)
    _write_json(PROCESSED_DIR / "spatial_results.json", spatial)
    latest.to_csv(PROCESSED_DIR / "municipalities_acs2024.csv", index=False)
    latest.to_json(PROCESSED_DIR / "municipalities_acs2024.json", orient="records", indent=2)

    baseline_rent = state_latest.get("B25064_001E") or float(
        pd.to_numeric(latest["median_gross_rent"], errors="coerce").median()
    )
    baseline_qty = state_latest.get("B25003_003E")
    if baseline_qty is None:
        baseline_qty = float(pd.to_numeric(latest["renter_occupied"], errors="coerce").sum())

    simulator = {
        "disclosure": (
            "All Policy Lab outputs are hypothetical comparative-static simulations. "
            "They are not forecasts of Massachusetts rents and are not estimated from "
            "the municipal Census panel."
        ),
        "baseline_price_source": (
            "ACS 2024 5-year Massachusetts statewide median gross rent, table B25064."
        ),
        "baseline_quantity_source": (
            "ACS 2024 5-year Massachusetts statewide renter-occupied housing units, table B25003."
        ),
        "baseline_price": baseline_rent,
        "baseline_quantity": baseline_qty,
        "default_supply_elasticity": DEFAULT_SUPPLY_ELASTICITY,
        "default_demand_elasticity": DEFAULT_DEMAND_ELASTICITY,
        "known_answers": {
            "linear": known_answer_linear(),
            "isoelastic": known_answer_isoelastic(),
        },
        "extreme_value_checks": extreme_value_checks(),
        "example_supply_expansion_10pct": {
            "linear": simulate_scenario(
                "linear",
                float(baseline_rent),
                float(baseline_qty),
                DEFAULT_DEMAND_ELASTICITY,
                DEFAULT_SUPPLY_ELASTICITY,
                supply_shift_pct=10,
            ).to_dict(),
            "isoelastic": simulate_scenario(
                "isoelastic",
                float(baseline_rent),
                float(baseline_qty),
                DEFAULT_DEMAND_ELASTICITY,
                DEFAULT_SUPPLY_ELASTICITY,
                supply_shift_pct=10,
            ).to_dict(),
        },
        "target_rent_cut_5pct": required_supply_shift_for_rent_cut(
            "isoelastic",
            float(baseline_rent),
            float(baseline_qty),
            DEFAULT_DEMAND_ELASTICITY,
            DEFAULT_SUPPLY_ELASTICITY,
            5.0,
        ),
        "affordability_example": affordability_rent_ceiling(
            float(state_latest["B25119_003E"]) / 12.0
            if state_latest.get("B25119_003E")
            else 5000.0,
            0.30,
        ),
        "heatmap": elasticity_heatmap(
            float(baseline_rent),
            float(baseline_qty),
            10.0,
            demand_values=[-1.2, -0.9, -0.67, -0.5, -0.3],
            supply_values=[0.4, 0.86, 1.2, 1.52, 2.5],
            model="isoelastic",
        ),
        "scenario_band": scenario_band(float(baseline_rent), float(baseline_qty), 10.0),
        "analytical_numerical_check": analytical_numerical_gap(
            float(baseline_rent), float(baseline_qty), DEFAULT_DEMAND_ELASTICITY, DEFAULT_SUPPLY_ELASTICITY
        ),
        "comparative_statics": comparative_statics(DEFAULT_DEMAND_ELASTICITY, DEFAULT_SUPPLY_ELASTICITY),
        "rent_ceiling_binding": rent_ceiling_welfare(
            float(baseline_rent), float(baseline_qty), DEFAULT_DEMAND_ELASTICITY, DEFAULT_SUPPLY_ELASTICITY, float(baseline_rent) * 0.9
        ),
        "rent_ceiling_nonbinding": rent_ceiling_welfare(
            float(baseline_rent), float(baseline_qty), DEFAULT_DEMAND_ELASTICITY, DEFAULT_SUPPLY_ELASTICITY, float(baseline_rent) * 1.1
        ),
        "monte_carlo": monte_carlo(float(baseline_rent), float(baseline_qty)),
    }

    quality = build_quality_report(
        latest,
        earlier,
        geo_count=len(geo_attrs),
        bps_reports=bps_reports,
        acs_sources={"latest": sources_latest, "earlier": sources_earlier},
        extra={
            "cpi": {
                "series_id": CPI_SERIES_ID,
                "base_year": CPI_BASE_YEAR,
                "annual_averages": {str(k): v for k, v in sorted(cpi.items())},
            },
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "geoid_crosswalk_2019_to_2024": geoid_crosswalk,
            "missing_rent_audit": audit,
        },
    )
    _write_json(PROCESSED_DIR / "data_quality_report.json", quality)

    analysis = {
        "headline": _headline(latest, state_latest),
        "state_benchmarks": {"latest": state_latest, "earlier": state_earlier},
        "descriptives": descriptives,
        "cross_section": cross_section,
        "panel": panel,
        "simulator_validation": {
            "known_answers": simulator["known_answers"],
            "extreme_value_checks": simulator["extreme_value_checks"],
        },
        "causal_limitations": panel["limitations"],
        "core_suite": core_suite,
        "robustness": robustness,
        "spatial": {
            "n": spatial["n"],
            "weights": spatial["weights"],
            "moran_ln_rent": spatial["moran_ln_rent"],
            "moran_ols_residuals": spatial["moran_ols_residuals"],
            "sar": spatial["sar"],
            "sem": spatial["sem"],
            "ols_spatial_sample": spatial["ols_spatial_sample"],
            "notes": spatial["notes"],
            "lisa": spatial["lisa"],
        },
        "first_difference_investigation": robustness["first_difference_investigation"],
    }
    _write_json(PROCESSED_DIR / "analysis_results.json", analysis)
    _write_json(PROCESSED_DIR / "simulator_validation.json", simulator)

    municipalities = records_from_frame(latest)
    earlier_records = records_from_frame(
        earlier[
            [
                c
                for c in [
                    "geoid",
                    "median_gross_rent",
                    "median_gross_rent_moe",
                    "median_hh_income",
                    "median_renter_hh_income",
                    "population",
                    "households",
                    "housing_units",
                    "rental_vacancy_rate",
                    "rent_burden_30_rate",
                    "rent_to_income_renter",
                    "median_gross_rent_real",
                    "permits_per_1k_units_2019",
                    "bps_2019_units_total_imputed",
                ]
                if c in earlier.columns
            ]
        ]
    )
    bundle = {
        "meta": {
            "title": "Massachusetts Housing Economics Lab",
            "author": "Wilfred Assolloh",
            "affiliation": "Bunker Hill Community College",
            "contact": "wilfredassolloh@gmail.com",
            "acs_latest_year": ACS_LATEST_YEAR,
            "acs_latest_period": "2020-2024",
            "acs_earlier_year": ACS_EARLIER_YEAR,
            "acs_earlier_period": "2015-2019",
            "cpi_series_id": CPI_SERIES_ID,
            "cpi_base_year": CPI_BASE_YEAR,
            "n_municipalities": N_MUNICIPALITIES,
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        },
        "headline": analysis["headline"],
        "municipalities": municipalities,
        "earlier": earlier_records,
        "quality": quality,
        "analysis": analysis,
        "simulator": simulator,
    }
    _write_json(WEB_SRC_DATA / "lab.json", bundle)
    _write_json(WEB_PUBLIC_DATA / "lab.json", bundle)
    _write_json(WEB_PUBLIC_DATA / "municipalities.json", {"municipalities": municipalities})
    _write_json(WEB_PUBLIC_DATA / "analysis.json", analysis)
    _write_json(WEB_PUBLIC_DATA / "data_quality_report.json", quality)
    _write_json(WEB_PUBLIC_DATA / "missing_rent_audit.json", audit)
    _write_json(WEB_PUBLIC_DATA / "data_dictionary.json", dictionary)
    _write_json(WEB_PUBLIC_DATA / "robustness_suite.json", robustness)
    _write_json(WEB_PUBLIC_DATA / "spatial_results.json", spatial)
    latest.to_csv(WEB_PUBLIC_DATA / "municipalities_acs2024.csv", index=False)
    earlier.to_csv(WEB_PUBLIC_DATA / "municipalities_acs2019.csv", index=False)
    print("Running v7 MBTA, Conley, and measurement-error analyses...")
    from scripts.run_v7 import main as run_v7

    run_v7()
    print("Pipeline complete.")
    print(json.dumps(analysis["headline"], indent=2))


if __name__ == "__main__":
    main()
