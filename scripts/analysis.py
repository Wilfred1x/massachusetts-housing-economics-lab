"""Descriptive statistics, correlations, OLS, and two-period panel models."""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.diagnostic import het_breuschpagan, het_white
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.stattools import jarque_bera

from scripts.utils import json_ready

DESC_VARS = [
    "median_gross_rent",
    "median_hh_income",
    "median_renter_hh_income",
    "rent_to_income_renter",
    "rent_burden_30_rate",
    "severe_rent_burden_50_rate",
    "rental_vacancy_rate",
    "renter_share",
    "homeownership_rate",
    "population",
    "housing_units",
    "permits_per_1k_units_2024",
    "real_rent_growth",
    "population_growth",
    "housing_stock_growth",
]


def _clean(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def describe_variable(series: pd.Series, weights: pd.Series | None = None) -> dict[str, Any]:
    s = _clean(series).dropna()
    if s.empty:
        return {"n": 0}
    out: dict[str, Any] = {
        "n": int(s.shape[0]),
        "mean": float(s.mean()),
        "sd": float(s.std(ddof=1)) if len(s) > 1 else None,
        "min": float(s.min()),
        "p10": float(s.quantile(0.10)),
        "p25": float(s.quantile(0.25)),
        "p50": float(s.quantile(0.50)),
        "p75": float(s.quantile(0.75)),
        "p90": float(s.quantile(0.90)),
        "max": float(s.max()),
        "unweighted_median": float(s.median()),
    }
    if weights is not None:
        w = pd.to_numeric(weights, errors="coerce")
        aligned = pd.concat([s, w], axis=1, join="inner").dropna()
        aligned.columns = ["x", "w"]
        aligned = aligned[aligned["w"] > 0]
        if not aligned.empty:
            order = aligned.sort_values("x")
            cum = order["w"].cumsum()
            cutoff = 0.5 * order["w"].sum()
            weighted_median = float(order.loc[cum >= cutoff, "x"].iloc[0])
            out["weighted_median"] = weighted_median
            out["weighted_mean"] = float(np.average(aligned["x"], weights=aligned["w"]))
    # 95% CI for the mean
    if len(s) > 1:
        se = float(s.std(ddof=1) / np.sqrt(len(s)))
        tcrit = float(stats.t.ppf(0.975, df=len(s) - 1))
        out["mean_ci95"] = [float(s.mean() - tcrit * se), float(s.mean() + tcrit * se)]
    return out


def correlation_matrix(df: pd.DataFrame, columns: list[str]) -> dict[str, Any]:
    sub = df[columns].apply(pd.to_numeric, errors="coerce")
    pearson = sub.corr(method="pearson")
    spearman = sub.corr(method="spearman")
    return {
        "columns": columns,
        "pearson": pearson.round(4).where(pearson.notna(), None).values.tolist(),
        "spearman": spearman.round(4).where(spearman.notna(), None).values.tolist(),
        "n_pairwise_note": "Correlations use pairwise complete observations.",
    }


def rankings(df: pd.DataFrame, column: str, n: int = 10) -> dict[str, Any]:
    sub = df[["geoid", "name", column]].copy()
    sub[column] = pd.to_numeric(sub[column], errors="coerce")
    sub = sub.dropna()
    high = sub.sort_values(column, ascending=False).head(n)
    low = sub.sort_values(column, ascending=True).head(n)
    return {
        "highest": high.to_dict(orient="records"),
        "lowest": low.to_dict(orient="records"),
    }


def _fit_ols(y: pd.Series, x: pd.DataFrame, cov: str = "HC3"):
    x_const = sm.add_constant(x, has_constant="add")
    model = sm.OLS(y, x_const, missing="drop")
    return model.fit(cov_type=cov)


def _coef_table(result) -> list[dict[str, Any]]:
    rows = []
    for name in result.params.index:
        rows.append(
            {
                "term": str(name),
                "coef": json_ready(result.params[name]),
                "std_err": json_ready(result.bse[name]),
                "t": json_ready(result.tvalues[name]),
                "p_value": json_ready(result.pvalues[name]),
                "ci95_low": json_ready(result.conf_int().loc[name, 0]),
                "ci95_high": json_ready(result.conf_int().loc[name, 1]),
            }
        )
    return rows


def _vif_table(x: pd.DataFrame) -> list[dict[str, Any]]:
    x_const = sm.add_constant(x, has_constant="add")
    rows = []
    for i, name in enumerate(x_const.columns):
        if name == "const":
            continue
        try:
            vif = float(variance_inflation_factor(x_const.values, i))
        except Exception:
            vif = None
        rows.append({"term": str(name), "vif": json_ready(vif)})
    return rows


def _hetero_tests(result) -> dict[str, Any]:
    out: dict[str, Any] = {}
    try:
        bp = het_breuschpagan(result.resid, result.model.exog)
        out["breusch_pagan"] = {
            "lm_stat": json_ready(bp[0]),
            "lm_pvalue": json_ready(bp[1]),
            "f_stat": json_ready(bp[2]),
            "f_pvalue": json_ready(bp[3]),
        }
    except Exception as exc:  # noqa: BLE001
        out["breusch_pagan"] = {"error": str(exc)}
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            white = het_white(result.resid, result.model.exog)
        out["white"] = {
            "lm_stat": json_ready(white[0]),
            "lm_pvalue": json_ready(white[1]),
            "f_stat": json_ready(white[2]),
            "f_pvalue": json_ready(white[3]),
        }
    except Exception as exc:  # noqa: BLE001
        out["white"] = {"error": str(exc)}
    try:
        jb = jarque_bera(result.resid)
        out["jarque_bera"] = {
            "stat": json_ready(jb[0]),
            "pvalue": json_ready(jb[1]),
            "skew": json_ready(jb[2]),
            "kurtosis": json_ready(jb[3]),
        }
    except Exception as exc:  # noqa: BLE001
        out["jarque_bera"] = {"error": str(exc)}
    resid = pd.Series(result.resid)
    out["residual_summary"] = {
        "n": int(resid.shape[0]),
        "mean": json_ready(resid.mean()),
        "sd": json_ready(resid.std(ddof=1)),
        "min": json_ready(resid.min()),
        "max": json_ready(resid.max()),
    }
    return out


def _model_payload(name: str, result, x: pd.DataFrame, notes: str) -> dict[str, Any]:
    return {
        "name": name,
        "nobs": int(result.nobs),
        "r_squared": json_ready(result.rsquared),
        "adj_r_squared": json_ready(result.rsquared_adj),
        "f_pvalue": json_ready(result.f_pvalue),
        "cov_type": result.cov_type,
        "coefficients": _coef_table(result),
        "vif": _vif_table(x),
        "diagnostics": _hetero_tests(result),
        "notes": notes,
    }


def run_cross_section(df: pd.DataFrame) -> dict[str, Any]:
    work = df.copy()
    work["ln_rent"] = np.log(pd.to_numeric(work["median_gross_rent"], errors="coerce"))
    work["ln_income"] = np.log(pd.to_numeric(work["median_hh_income"], errors="coerce"))
    work["ln_population"] = np.log(pd.to_numeric(work["population"], errors="coerce"))
    work["vacancy"] = pd.to_numeric(work["rental_vacancy_rate"], errors="coerce")
    work["permits"] = pd.to_numeric(work["permits_per_1k_units_2024"], errors="coerce")
    work["renter_share"] = pd.to_numeric(work["renter_share"], errors="coerce")
    needed = ["ln_rent", "ln_income", "vacancy", "permits", "renter_share", "ln_population", "county_fips"]
    sample = work.dropna(subset=needed).copy()

    x_base = sample[["ln_income", "vacancy", "permits", "renter_share", "ln_population"]]
    y = sample["ln_rent"]
    base = _fit_ols(y, x_base)

    county_dummies = pd.get_dummies(sample["county_fips"], prefix="county", drop_first=True, dtype=float)
    x_fe = pd.concat([x_base, county_dummies], axis=1)
    fe = _fit_ols(y, x_fe)

    # Robustness: drop |z| > 3 on ln_rent
    z = (sample["ln_rent"] - sample["ln_rent"].mean()) / sample["ln_rent"].std(ddof=1)
    trimmed = sample.loc[z.abs() <= 3]
    robust_trim = _fit_ols(
        trimmed["ln_rent"],
        trimmed[["ln_income", "vacancy", "permits", "renter_share", "ln_population"]],
    )

    # Weighted by households
    w = pd.to_numeric(sample["households"], errors="coerce")
    x_w = sm.add_constant(x_base, has_constant="add")
    wls = sm.WLS(y, x_w, weights=w, missing="drop").fit(cov_type="HC3")

    # Alternative control: renter income instead of all-household income
    alt = sample.copy()
    alt["ln_renter_income"] = np.log(pd.to_numeric(alt["median_renter_hh_income"], errors="coerce"))
    alt = alt.dropna(subset=["ln_renter_income"])
    alt_fit = _fit_ols(
        alt["ln_rent"],
        alt[["ln_renter_income", "vacancy", "permits", "renter_share", "ln_population"]],
    )

    return {
        "sample_rule": (
            "Municipalities with observed median gross rent, median household income, "
            "rental vacancy, 2024 permits per 1,000 housing units, renter share, and population."
        ),
        "baseline_log_ols": _model_payload(
            "Cross-section log OLS, HC3",
            base,
            x_base,
            "Dependent variable: ln(median gross rent). HC3 robust standard errors.",
        ),
        "county_fe_log_ols": _model_payload(
            "Cross-section log OLS with county fixed effects, HC3",
            fe,
            x_fe,
            "County indicators absorb time-invariant county-level differences. Still not causal.",
        ),
        "robustness_exclude_rent_outliers": _model_payload(
            "Robustness: exclude |z|>3 ln(rent)",
            robust_trim,
            trimmed[["ln_income", "vacancy", "permits", "renter_share", "ln_population"]],
            "Same specification after dropping municipal ln(rent) outliers.",
        ),
        "robustness_household_weighted": {
            "name": "Robustness: household-weighted WLS, HC3",
            "nobs": int(wls.nobs),
            "r_squared": json_ready(wls.rsquared),
            "coefficients": _coef_table(wls),
            "notes": "Weights equal ACS household counts. HC3 standard errors.",
        },
        "robustness_renter_income": _model_payload(
            "Robustness: ln(median renter household income)",
            alt_fit,
            alt[["ln_renter_income", "vacancy", "permits", "renter_share", "ln_population"]],
            "Replaces all-household income with renter-household income.",
        ),
    }


def run_panel(latest: pd.DataFrame, earlier: pd.DataFrame, bps_latest: str, bps_earlier: str) -> dict[str, Any]:
    a = latest.copy()
    b = earlier.copy()
    a["period"] = 1
    b["period"] = 0
    a["permits_per_1k"] = pd.to_numeric(a[bps_latest], errors="coerce")
    b["permits_per_1k"] = pd.to_numeric(b[bps_earlier], errors="coerce")
    cols = [
        "geoid",
        "period",
        "median_gross_rent",
        "median_hh_income",
        "rental_vacancy_rate",
        "permits_per_1k",
        "renter_share",
        "population",
        "county_fips",
    ]
    panel = pd.concat([a[cols], b[cols]], ignore_index=True)
    panel["ln_rent"] = np.log(pd.to_numeric(panel["median_gross_rent"], errors="coerce"))
    panel["ln_income"] = np.log(pd.to_numeric(panel["median_hh_income"], errors="coerce"))
    panel["ln_population"] = np.log(pd.to_numeric(panel["population"], errors="coerce"))

    wide = panel.pivot(index="geoid", columns="period")
    fd = pd.DataFrame(index=wide.index)
    for col in ["ln_rent", "ln_income", "rental_vacancy_rate", "permits_per_1k", "renter_share", "ln_population"]:
        fd[f"d_{col}"] = wide[(col, 1)] - wide[(col, 0)]
    fd = fd.dropna()
    y = fd["d_ln_rent"]
    x = fd[["d_ln_income", "d_rental_vacancy_rate", "d_permits_per_1k", "d_renter_share", "d_ln_population"]]
    result = _fit_ols(y, x)

    return {
        "design": (
            "Two-period first-difference / municipality fixed-effects model comparing "
            "ACS 2015-2019 with ACS 2020-2024. First differences absorb time-invariant "
            "municipal heterogeneity."
        ),
        "n_municipalities": int(fd.shape[0]),
        "model": _model_payload(
            "First-difference panel, HC3",
            result,
            x,
            (
                "HC3 robust SEs. ACS 5-year estimates have overlapping sampling error within "
                "each vintage and measurement error from published MOEs. Coefficients are "
                "conditional associations, not causal effects of permits or income."
            ),
        ),
        "limitations": [
            "ACS 5-year estimates are period averages, not point-in-time annual rents.",
            "Published ACS margins of error imply classical measurement error that attenuates coefficients.",
            "Building permits are a noisy proxy for completed supply and may be imputed when months reported are low.",
            "Unobserved demand shocks, zoning changes, and COVID-era migration can confound first differences.",
            "Two periods identify within-municipality associations; they do not establish causality.",
        ],
    }


def hypothesis_tests(df: pd.DataFrame) -> dict[str, Any]:
    rent = pd.to_numeric(df["median_gross_rent"], errors="coerce")
    income = pd.to_numeric(df["median_hh_income"], errors="coerce")
    pair = pd.concat([rent, income], axis=1).dropna()
    pair.columns = ["rent", "income"]
    pearson = stats.pearsonr(pair["rent"], pair["income"])
    spearman = stats.spearmanr(pair["rent"], pair["income"])

    burden = pd.to_numeric(df["rent_burden_30_rate"], errors="coerce").dropna()
    # Test whether mean municipal rent-burden rate differs from 0.50
    t_burden = stats.ttest_1samp(burden, 0.50)

    growth = pd.to_numeric(df["real_rent_growth"], errors="coerce").dropna()
    t_growth = stats.ttest_1samp(growth, 0.0)

    return {
        "rent_income_pearson": {
            "r": json_ready(pearson.statistic),
            "p_value": json_ready(pearson.pvalue),
            "n": int(pair.shape[0]),
        },
        "rent_income_spearman": {
            "rho": json_ready(spearman.statistic),
            "p_value": json_ready(spearman.pvalue),
            "n": int(pair.shape[0]),
        },
        "mean_rent_burden_vs_half": {
            "mean": json_ready(burden.mean()),
            "t": json_ready(t_burden.statistic),
            "p_value": json_ready(t_burden.pvalue),
            "n": int(burden.shape[0]),
            "null": "Municipal mean rent-burden rate equals 0.50",
        },
        "mean_real_rent_growth_vs_zero": {
            "mean": json_ready(growth.mean()),
            "t": json_ready(t_growth.statistic),
            "p_value": json_ready(t_growth.pvalue),
            "n": int(growth.shape[0]),
            "null": "Municipal mean real rent growth equals 0",
        },
    }


def run_descriptives(df: pd.DataFrame) -> dict[str, Any]:
    weights = df["households"] if "households" in df.columns else None
    descriptives = {}
    for col in DESC_VARS:
        if col in df.columns:
            descriptives[col] = describe_variable(df[col], weights)
    corr_cols = [
        c
        for c in [
            "median_gross_rent",
            "median_hh_income",
            "rent_to_income_renter",
            "rent_burden_30_rate",
            "rental_vacancy_rate",
            "renter_share",
            "permits_per_1k_units_2024",
            "population",
        ]
        if c in df.columns
    ]
    return {
        "descriptives": descriptives,
        "correlations": correlation_matrix(df, corr_cols),
        "rankings": {
            "median_gross_rent": rankings(df, "median_gross_rent"),
            "rent_to_income_renter": rankings(df, "rent_to_income_renter"),
            "rent_burden_30_rate": rankings(df, "rent_burden_30_rate"),
            "permits_per_1k_units_2024": rankings(df, "permits_per_1k_units_2024"),
        },
        "hypothesis_tests": hypothesis_tests(df),
    }
