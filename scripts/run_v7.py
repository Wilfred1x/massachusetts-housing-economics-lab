"""Run the v7 MBTA policy study, Conley inference, and measurement-error analysis."""

from __future__ import annotations

import json

import pandas as pd
import statsmodels.api as sm

from scripts.config import PROCESSED_DIR, WEB_PUBLIC_DATA, WEB_SRC_DATA
from scripts.conley import conley_se_table
from scripts.fetch_mbta import attach_mbta, fetch_mbta_classifications
from scripts.mbta_study import run_mbta_study
from scripts.measurement_error import run_measurement_error
from scripts.utils import json_ready


def _fit_conley_model(latest: pd.DataFrame, required: list[str], mapping: dict[str, str], note: str) -> dict:
    import math

    sample = latest.dropna(subset=required + ["centroid_lat", "centroid_lon"]).copy()
    y = sample["median_gross_rent"].astype(float).map(math.log)
    cols = {}
    for name, source in mapping.items():
        series = sample[source].astype(float)
        cols[name] = series.map(math.log) if name.startswith("ln_") else series
    x = sm.add_constant(pd.DataFrame(cols))
    ols = sm.OLS(y, x).fit()
    hc3 = sm.OLS(y, x).fit(cov_type="HC3")
    conley = conley_se_table(ols, sample["centroid_lat"], sample["centroid_lon"])
    coefficients = []
    for name in ols.params.index:
        conley_row = next(row for row in conley["30km"]["coefficients"] if row["term"] == name)
        coefficients.append(
            {
                "term": name,
                "coef": json_ready(ols.params[name]),
                "hc3_se": json_ready(hc3.bse[name]),
                "hc3_ci95_low": json_ready(hc3.conf_int().loc[name, 0]),
                "hc3_ci95_high": json_ready(hc3.conf_int().loc[name, 1]),
                "conley_30km_se": conley_row["conley_se"],
                "conley_30km_ci95_low": conley_row["ci95_low"],
                "conley_30km_ci95_high": conley_row["ci95_high"],
            }
        )
    return {
        "note": note,
        "regressors": ["const", *mapping.keys()],
        "nobs": int(ols.nobs),
        "r_squared": json_ready(float(ols.rsquared)),
        "coefficients": coefficients,
        "conley": conley,
        "income_measure": "median household income, ACS table B19013",
        "regression": "multivariate log-log OLS",
    }


def _write(path, payload) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    latest = pd.read_csv(PROCESSED_DIR / "municipalities_acs2024.csv", dtype={"geoid": str})
    earlier = pd.read_csv(PROCESSED_DIR / "municipalities_acs2019.csv", dtype={"geoid": str})
    latest["geoid"] = latest["geoid"].str.zfill(10)
    earlier["geoid"] = earlier["geoid"].str.zfill(10)

    mbta = fetch_mbta_classifications()
    latest, mbta_report = attach_mbta(latest, mbta)
    if mbta_report["n_section_3a"] != 177 or mbta_report["unmatched_official_names"]:
        raise RuntimeError(f"MBTA classification match failed: {mbta_report}")

    models = {
        "model_a_baseline": _fit_conley_model(
            latest,
            ["median_gross_rent", "median_hh_income", "rental_vacancy_rate", "permits_per_1k_units_2024", "renter_share", "population"],
            {
                "ln_income": "median_hh_income",
                "rental_vacancy_rate": "rental_vacancy_rate",
                "permits_per_1k_units_2024": "permits_per_1k_units_2024",
                "renter_share": "renter_share",
                "ln_population": "population",
            },
            "Original baseline multivariate log-log OLS. Income is overall median household income, ACS table B19013.",
        ),
        "model_b_expanded": _fit_conley_model(
            latest,
            [
                "median_gross_rent",
                "median_hh_income",
                "rental_vacancy_rate",
                "permits_per_1k_beginning_stock",
                "renter_share",
                "population",
                "bachelors_or_higher_share",
                "population_density",
                "distance_to_boston_miles",
                "housing_age_2024",
                "unemployment_rate",
            ],
            {
                "ln_income": "median_hh_income",
                "rental_vacancy_rate": "rental_vacancy_rate",
                "permits_per_1k_beginning_stock": "permits_per_1k_beginning_stock",
                "renter_share": "renter_share",
                "ln_population": "population",
                "bachelors_or_higher_share": "bachelors_or_higher_share",
                "ln_density": "population_density",
                "distance_to_boston_miles": "distance_to_boston_miles",
                "housing_age_2024": "housing_age_2024",
                "unemployment_rate": "unemployment_rate",
            },
            "Expanded multivariate log-log OLS with education, density, distance to Boston, housing age, and unemployment. Income is overall median household income, ACS table B19013.",
        ),
        "model_v7_reduced": _fit_conley_model(
            latest,
            ["median_gross_rent", "median_hh_income", "rental_vacancy_rate", "population"],
            {
                "ln_income": "median_hh_income",
                "rental_vacancy_rate": "rental_vacancy_rate",
                "ln_population": "population",
            },
            "Reduced v7 multivariate log-log OLS with income, vacancy, and population only. This is not the expanded-controls specification.",
        ),
    }
    conley = models["model_a_baseline"]["conley"]

    mbta_study = run_mbta_study(latest, earlier)
    measurement = run_measurement_error(latest, earlier)

    motivations = {
        "baseline_log_ols": "Tests whether municipal rents rise with income after vacancy and population scale, the omitted-amenity concern remaining.",
        "wls_renter_weighted": "Tests whether the rent-income association changes when towns are weighted by renter population.",
        "quantile_regression": "Tests whether the rent-income association differs across the rent distribution.",
        "county_fixed_effects": "Tests whether the association survives county-level omitted regional amenities.",
        "conley_spatial_hac": "Tests whether inference changes once residual spatial autocorrelation is allowed within 15, 30, and 50 km.",
        "first_difference": "Tests whether within-municipality income changes line up with rent changes after ACS measurement noise.",
        "mbta_did": "Tests whether Section 3A communities changed permitted multifamily supply relative to other municipalities after enactment.",
    }

    econometric = {
        "motivation": motivations,
        "models": models,
        "baseline_ols_coefficients": models["model_a_baseline"]["coefficients"],
        "conley": models["model_a_baseline"]["conley"],
        "primary_inference": (
            "Conley 30 km spatial HAC standard errors are reported separately for the baseline and expanded "
            "specifications. HC3 standard errors from one specification are not compared with Conley standard "
            "errors from the other."
        ),
        "nobs": models["model_a_baseline"]["nobs"],
        "specification_note": (
            "Model A is the original baseline log-log OLS. Model B adds Census and TIGER controls. "
            "The reduced v7 model is reported separately because its income coefficient is not the expanded-controls coefficient."
        ),
    }

    _write(PROCESSED_DIR / "mbta_communities.json", {"classification": mbta_report, "municipalities": latest.loc[latest["section_3a_community"], ["geoid", "name", "mbta_category", "compliance_deadline", "compliance_status"]].to_dict(orient="records")})
    _write(PROCESSED_DIR / "mbta_policy_study.json", mbta_study)
    _write(PROCESSED_DIR / "measurement_error_analysis.json", measurement)
    _write(PROCESSED_DIR / "econometric_results.json", econometric)

    latest.to_csv(PROCESSED_DIR / "municipalities_acs2024.csv", index=False)

    analysis = json.loads((PROCESSED_DIR / "analysis_results.json").read_text(encoding="utf-8"))
    analysis["motivations"] = motivations
    analysis["conley"] = conley
    analysis["econometric_models"] = models
    analysis["mbta_policy_study"] = mbta_study
    analysis["measurement_error"] = measurement
    analysis["central_question"] = (
        "What explains municipal rental prices and multifamily housing supply across Massachusetts' 351 municipalities, "
        "and what do spatial spillovers, ACS survey measurement error, and the MBTA Communities Act reveal about what "
        "municipal-level public data can and cannot causally identify?"
    )
    _write(PROCESSED_DIR / "analysis_results.json", analysis)

    spatial = json.loads((PROCESSED_DIR / "spatial_results.json").read_text(encoding="utf-8"))
    spatial["conley"] = conley
    spatial["econometric_models"] = models
    _write(PROCESSED_DIR / "spatial_results.json", spatial)

    for folder in (WEB_PUBLIC_DATA,):
        _write(folder / "mbta_policy_study.json", mbta_study)
        _write(folder / "measurement_error_analysis.json", measurement)
        _write(folder / "econometric_results.json", econometric)
        _write(folder / "spatial_results.json", spatial)
        _write(folder / "analysis.json", analysis)

    lab = json.loads((WEB_SRC_DATA / "lab.json").read_text(encoding="utf-8"))
    lab["analysis"] = analysis
    # Keep municipality MBTA fields available to the map/table.
    by_geoid = latest.set_index("geoid")
    for row in lab["municipalities"]:
        geoid = str(row["geoid"]).zfill(10)
        if geoid in by_geoid.index:
            row["mbta_category"] = by_geoid.loc[geoid, "mbta_category"]
            row["section_3a_community"] = bool(by_geoid.loc[geoid, "section_3a_community"])
    _write(WEB_SRC_DATA / "lab.json", lab)
    _write(WEB_PUBLIC_DATA / "lab.json", lab)
    print(json.dumps({
        "mbta": mbta_report,
        "model_a_ln_income": next(row for row in models["model_a_baseline"]["coefficients"] if row["term"] == "ln_income"),
        "model_b_ln_income": next(row for row in models["model_b_expanded"]["coefficients"] if row["term"] == "ln_income"),
    }, indent=2))


if __name__ == "__main__":
    main()
