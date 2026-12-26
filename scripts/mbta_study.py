"""MBTA Communities Section 3A difference-in-differences and event study."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm

from scripts.conley import distance_matrix_km
from scripts.fetch_bps import fetch_bps_year, match_bps_to_municipalities
from scripts.utils import json_ready

YEARS = list(range(2015, 2025))
BASE_YEAR = 2020


def build_bps_panel(municipalities: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    frames = []
    coverage = {}
    geo = municipalities[["geoid", "name", "county_fips"]].copy()
    geo["geoid"] = geo["geoid"].astype(str).str.zfill(10)
    geo["county_fips"] = geo["county_fips"].astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(3)
    for year in YEARS:
        bps = fetch_bps_year(year)
        matched, report = match_bps_to_municipalities(bps, geo)
        coverage[str(year)] = {
            "matched_municipalities": report["matched_municipalities"],
            "name_matches": report["name_matches"],
            "unmatched_count": len(report["unmatched_municipalities"]),
        }
        piece = matched[
            [
                "geoid",
                "units_1_imputed",
                "units_2_imputed",
                "units_3_4_imputed",
                "units_5plus_imputed",
                "units_total_imputed",
                "match_method",
            ]
        ].copy()
        piece["year"] = year
        piece["units_2_4_imputed"] = piece["units_2_imputed"] + piece["units_3_4_imputed"]
        frames.append(piece)
    panel = pd.concat(frames, ignore_index=True)
    return panel, coverage


def _twfe(panel: pd.DataFrame, outcome: str, treat_col: str, post_col: str) -> dict[str, Any]:
    work = panel.dropna(subset=[outcome, treat_col, post_col, "geoid", "year"]).copy()
    work["treat_post"] = work[treat_col].astype(float) * work[post_col].astype(float)
    y = work[outcome].astype(float)
    # Municipality and year FE via dummies; treatment main effect absorbed by municipality FE.
    muni = pd.get_dummies(work["geoid"], prefix="m", drop_first=True, dtype=float)
    year = pd.get_dummies(work["year"], prefix="y", drop_first=True, dtype=float)
    x = pd.concat([work[["treat_post"]], muni, year], axis=1)
    x = sm.add_constant(x, has_constant="add")
    clustered = sm.OLS(y, x).fit(cov_type="cluster", cov_kwds={"groups": work["geoid"]})
    row = {
        "term": "treat_post",
        "coef": json_ready(clustered.params["treat_post"]),
        "cluster_se": json_ready(clustered.bse["treat_post"]),
        "ci95_low": json_ready(clustered.conf_int().loc["treat_post", 0]),
        "ci95_high": json_ready(clustered.conf_int().loc["treat_post", 1]),
        "p_value": json_ready(clustered.pvalues["treat_post"]),
    }
    conley = _panel_conley(clustered, work, cutoff_km=30.0)
    row["conley_30km_se"] = conley["se"]
    row["conley_30km_ci95_low"] = conley["ci95_low"]
    row["conley_30km_ci95_high"] = conley["ci95_high"]
    return {
        "nobs": int(clustered.nobs),
        "n_municipalities": int(work["geoid"].nunique()),
        "outcome": outcome,
        "coefficient": row,
        "motivation": (
            "Early enactment-based comparison: two-way fixed effects compare within-municipality "
            "permit changes after January 2021. Statutory enactment does not coincide with the "
            "staggered 2023-2025 zoning compliance deadlines."
        ),
    }


def _panel_conley(result, work: pd.DataFrame, cutoff_km: float) -> dict[str, float]:
    towns = work[["geoid", "centroid_lat", "centroid_lon"]].drop_duplicates("geoid").sort_values("geoid")
    town_index = {g: i for i, g in enumerate(towns["geoid"])}
    dist = distance_matrix_km(towns["centroid_lat"].to_numpy(), towns["centroid_lon"].to_numpy())
    x = np.asarray(result.model.exog, dtype=float)
    resid = np.asarray(result.resid, dtype=float)
    scores = x * resid[:, None]
    # Panel Conley uses municipality-summed scores and municipal centroid distances.
    summed = np.zeros((len(towns), scores.shape[1]))
    for i, geoid in enumerate(work["geoid"]):
        summed[town_index[geoid]] += scores[i]
    # Reconstruct a town-level covariance using the summed scores and the TWFE bread.
    k = x.shape[1]
    meat = np.zeros((k, k))
    for i in range(len(towns)):
        weights = np.where(dist[i] < cutoff_km, 1.0 - dist[i] / cutoff_km, 0.0)
        weights[i] = 1.0
        meat += np.outer(summed[i], weights @ summed)
    bread = np.linalg.pinv(x.T @ x)
    cov = bread @ meat @ bread
    names = list(result.model.exog_names)
    idx = names.index("treat_post")
    se = float(np.sqrt(max(cov[idx, idx], 0.0)))
    coef = float(result.params["treat_post"])
    return {
        "se": json_ready(se),
        "ci95_low": json_ready(coef - 1.96 * se),
        "ci95_high": json_ready(coef + 1.96 * se),
    }


def _event_study(panel: pd.DataFrame, outcome: str, treat_col: str) -> dict[str, Any]:
    work = panel.dropna(subset=[outcome, treat_col, "geoid", "year"]).copy()
    years = sorted(work["year"].unique())
    interact_cols = []
    for year in years:
        if year == BASE_YEAR:
            continue
        col = f"treat_x_{year}"
        work[col] = work[treat_col].astype(float) * (work["year"] == year).astype(float)
        interact_cols.append(col)
    muni = pd.get_dummies(work["geoid"], prefix="m", drop_first=True, dtype=float)
    year_fe = pd.get_dummies(work["year"], prefix="y", drop_first=True, dtype=float)
    x = sm.add_constant(pd.concat([work[interact_cols], muni, year_fe], axis=1), has_constant="add")
    fit = sm.OLS(work[outcome].astype(float), x).fit(cov_type="cluster", cov_kwds={"groups": work["geoid"]})
    leads = [f"treat_x_{year}" for year in years if year < BASE_YEAR]
    # Joint pre-trend test.
    r = np.zeros((len(leads), len(fit.params)))
    names = list(fit.params.index)
    for i, lead in enumerate(leads):
        r[i, names.index(lead)] = 1.0
    wald = fit.wald_test(r, scalar=True, use_f=False)
    wald_chi2 = float(wald.statistic)
    q = len(leads)
    n_clusters = int(work["geoid"].nunique())
    f_stat = wald_chi2 / q
    from scipy import stats as scipy_stats

    wald_p = float(scipy_stats.chi2.sf(wald_chi2, q))
    f_p = float(scipy_stats.f.sf(f_stat, q, n_clusters - 1))
    rows = []
    for year in years:
        if year == BASE_YEAR:
            rows.append({"year": int(year), "coef": 0.0, "cluster_se": 0.0, "ci95_low": 0.0, "ci95_high": 0.0, "base": True})
            continue
        term = f"treat_x_{year}"
        rows.append(
            {
                "year": int(year),
                "coef": json_ready(fit.params[term]),
                "cluster_se": json_ready(fit.bse[term]),
                "ci95_low": json_ready(fit.conf_int().loc[term, 0]),
                "ci95_high": json_ready(fit.conf_int().loc[term, 1]),
                "p_value": json_ready(fit.pvalues[term]),
                "base": False,
            }
        )
    return {
        "outcome": outcome,
        "base_year": BASE_YEAR,
        "nobs": int(fit.nobs),
        "coefficients": rows,
        "pretrend_wald_chi2": json_ready(wald_chi2),
        "pretrend_wald_df": q,
        "pretrend_wald_p": json_ready(wald_p),
        "pretrend_f_stat": json_ready(f_stat),
        "pretrend_f_df1": q,
        "pretrend_f_df2": n_clusters - 1,
        "pretrend_f_p": json_ready(f_p),
        "pretrend_note": (
            "The joint pre-trend test is a Wald chi-square statistic with q restrictions. "
            "The finite-sample F statistic equals chi-square divided by q, with df2 = n_clusters - 1."
        ),
        "motivation": (
            "The event study tests whether Section 3A communities and other municipalities "
            "had parallel permit paths before the January 2021 enactment, and how gaps evolved afterward."
        ),
    }


def run_mbta_study(municipalities: pd.DataFrame, earlier: pd.DataFrame) -> dict[str, Any]:
    panel_raw, coverage = build_bps_panel(municipalities)
    stock = earlier[["geoid", "housing_units"]].rename(columns={"housing_units": "housing_units_2019"})
    meta = municipalities[
        [
            "geoid",
            "name",
            "section_3a_community",
            "mbta_category",
            "centroid_lat",
            "centroid_lon",
            "distance_to_boston_miles",
            "county_fips",
        ]
    ]
    panel = panel_raw.merge(meta, on="geoid", how="left").merge(stock, on="geoid", how="left")
    panel["asinh_multifamily"] = np.arcsinh(pd.to_numeric(panel["units_5plus_imputed"], errors="coerce"))
    panel["asinh_total"] = np.arcsinh(pd.to_numeric(panel["units_total_imputed"], errors="coerce"))
    panel["multifamily_per_1k_stock"] = [
        None if pd.isna(u) or pd.isna(h) or h == 0 else float(u) / float(h) * 1000.0
        for u, h in zip(panel["units_5plus_imputed"], panel["housing_units_2019"], strict=False)
    ]
    panel["post_enactment"] = (panel["year"] >= 2021).astype(int)
    panel["post_rapid_deadline"] = (panel["year"] >= 2024).astype(int)
    panel["treat_3a"] = panel["section_3a_community"].astype(int)
    panel["treat_rapid"] = (panel["mbta_category"] == "Rapid Transit").astype(int)

    non_3a = panel[~panel["section_3a_community"]].copy()
    rapid_vs_non = panel[panel["treat_rapid"].eq(1) | ~panel["section_3a_community"]].copy()
    rapid_vs_small = panel[panel["mbta_category"].isin(["Rapid Transit", "Adjacent Small Town"])].copy()
    near_boston = panel[pd.to_numeric(panel["distance_to_boston_miles"], errors="coerce") <= 35].copy()

    outcomes = ["asinh_multifamily", "multifamily_per_1k_stock", "asinh_total"]
    did = {}
    for outcome in outcomes:
        did[f"section_3a_vs_not__{outcome}"] = _twfe(panel, outcome, "treat_3a", "post_enactment")
        did[f"rapid_transit_vs_not_3a__{outcome}"] = _twfe(rapid_vs_non, outcome, "treat_rapid", "post_rapid_deadline")
        did[f"rapid_transit_vs_adjacent_small__{outcome}"] = _twfe(
            rapid_vs_small, outcome, "treat_rapid", "post_rapid_deadline"
        )
        did[f"section_3a_within_35_miles__{outcome}"] = _twfe(near_boston, outcome, "treat_3a", "post_enactment")

    events = {
        outcome: _event_study(panel, outcome, "treat_3a")
        for outcome in outcomes
    }
    events_rapid = _event_study(rapid_vs_non, "asinh_multifamily", "treat_rapid")

    return {
        "years": YEARS,
        "bps_coverage": coverage,
        "n_section_3a": int(municipalities["section_3a_community"].sum()),
        "n_not_section_3a": int((~municipalities["section_3a_community"]).sum()),
        "did": did,
        "event_study": events,
        "event_study_rapid_transit": events_rapid,
        "identification_limits": [
            "Section 3A was enacted in January 2021, but compliance deadlines run from December 2023 to December 2025.",
            "Municipal zoning changes can precede or lag permit issuance, so annual permits are an early supply indicator rather than a completed-rent outcome.",
            "Anticipation before formal compliance deadlines can contaminate pre-deadline years.",
            "Staggered deadlines mean a single post indicator does not match every community's legal compliance date.",
            "Boston is exempt from Section 3A and is included among the 174 municipalities not classified as Section 3A communities.",
        ],
        "panel_rows": int(len(panel)),
        "unused_non_3a_rows": int(len(non_3a)),
    }
