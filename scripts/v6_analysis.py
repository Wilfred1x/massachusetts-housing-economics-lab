"""Expanded econometric suite, diagnostics, and robustness lab."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.regression.quantile_regression import QuantReg
from statsmodels.stats.diagnostic import het_breuschpagan, het_white, linear_reset
from statsmodels.stats.outliers_influence import OLSInfluence, variance_inflation_factor

from scripts.utils import json_ready


def _sample(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    work = df.copy()
    for col in cols:
        work[col] = pd.to_numeric(work[col], errors="coerce")
    return work.dropna(subset=cols)


def _coef_table(result) -> list[dict[str, Any]]:
    ci = result.conf_int()
    rows = []
    for name in result.params.index:
        rows.append(
            {
                "term": str(name),
                "coef": json_ready(result.params[name]),
                "std_err": json_ready(result.bse[name]),
                "t": json_ready(result.tvalues[name]),
                "p_value": json_ready(result.pvalues[name]),
                "ci95_low": json_ready(ci.loc[name, 0]),
                "ci95_high": json_ready(ci.loc[name, 1]),
            }
        )
    return rows


def _fit_ols(y, x, cov="HC3"):
    x_const = sm.add_constant(x, has_constant="add")
    return sm.OLS(y, x_const, missing="drop").fit(cov_type=cov), x_const


def _model_payload(name: str, result, notes: str) -> dict[str, Any]:
    return {
        "name": name,
        "nobs": int(result.nobs),
        "r_squared": json_ready(getattr(result, "rsquared", None)),
        "cov_type": getattr(result, "cov_type", None),
        "coefficients": _coef_table(result),
        "notes": notes,
    }


def diagnostics(result, x_const: pd.DataFrame, names: pd.Series) -> dict[str, Any]:
    out: dict[str, Any] = {}
    bp = het_breuschpagan(result.resid, result.model.exog)
    out["breusch_pagan"] = {"lm_stat": json_ready(bp[0]), "lm_pvalue": json_ready(bp[1])}
    try:
        white = het_white(result.resid, result.model.exog)
        out["white"] = {"lm_stat": json_ready(white[0]), "lm_pvalue": json_ready(white[1])}
    except Exception as exc:  # noqa: BLE001
        out["white"] = {"error": str(exc)}
    try:
        reset = linear_reset(result, power=2, use_f=True)
        out["ramsey_reset"] = {
            "f_stat": json_ready(reset.fvalue),
            "p_value": json_ready(reset.pvalue),
        }
    except Exception as exc:  # noqa: BLE001
        out["ramsey_reset"] = {"error": str(exc)}
    vif = []
    for i, name in enumerate(x_const.columns):
        if name == "const":
            continue
        vif.append({"term": str(name), "vif": json_ready(variance_inflation_factor(x_const.values, i))})
    out["vif"] = vif
    influence = OLSInfluence(result)
    cooks = np.asarray(influence.cooks_distance[0])
    leverage = np.asarray(influence.hat_matrix_diag)
    fitted = np.asarray(result.fittedvalues)
    resid = np.asarray(result.resid)
    order = np.argsort(-cooks)
    top = []
    name_list = names.tolist()
    for idx in order[:10]:
        top.append(
            {
                "name": name_list[int(idx)],
                "cooks_d": json_ready(cooks[idx]),
                "leverage": json_ready(leverage[idx]),
                "residual": json_ready(resid[idx]),
            }
        )
    out["influential_municipalities"] = top
    out["residual_vs_fitted"] = [
        {"fitted": json_ready(f), "residual": json_ready(r)}
        for f, r in zip(np.asarray(fitted), np.asarray(resid), strict=False)
    ]
    # normal QQ data
    sorted_resid = np.sort(np.asarray(resid))
    n = len(sorted_resid)
    probs = (np.arange(1, n + 1) - 0.5) / n
    from scipy.stats import norm

    out["qq"] = [
        {"theoretical": json_ready(norm.ppf(p)), "sample": json_ready(v)}
        for p, v in zip(probs, sorted_resid, strict=False)
    ]
    out["residual_summary"] = {
        "n": int(n),
        "mean": json_ready(np.mean(resid)),
        "sd": json_ready(np.std(resid, ddof=1)),
        "min": json_ready(np.min(resid)),
        "max": json_ready(np.max(resid)),
    }
    return out


def run_core_suite(df: pd.DataFrame) -> dict[str, Any]:
    work = df.copy()
    work["ln_rent"] = np.log(pd.to_numeric(work["median_gross_rent"], errors="coerce"))
    work["ln_income"] = np.log(pd.to_numeric(work["median_hh_income"], errors="coerce"))
    work["ln_population"] = np.log(pd.to_numeric(work["population"], errors="coerce"))
    work["ln_density"] = np.log(pd.to_numeric(work["population_density"], errors="coerce"))
    base_cols = ["ln_rent", "median_gross_rent", "median_hh_income", "ln_income", "rental_vacancy_rate", "permits_per_1k_units_2024", "renter_share", "ln_population"]
    sample = _sample(work, base_cols)

    simple, _ = _fit_ols(sample["median_gross_rent"], sample[["median_hh_income"]])
    multiple, _ = _fit_ols(
        sample["median_gross_rent"],
        sample[["median_hh_income", "rental_vacancy_rate", "permits_per_1k_units_2024", "renter_share"]],
    )
    loglog, x_log = _fit_ols(
        sample["ln_rent"],
        sample[["ln_income", "rental_vacancy_rate", "permits_per_1k_units_2024", "renter_share", "ln_population"]],
    )
    semilog, _ = _fit_ols(
        sample["ln_rent"],
        sample[["median_hh_income", "rental_vacancy_rate", "permits_per_1k_units_2024", "renter_share"]],
    )

    expanded_cols = [
        "ln_rent",
        "ln_income",
        "rental_vacancy_rate",
        "permits_per_1k_beginning_stock",
        "renter_share",
        "ln_population",
        "bachelors_or_higher_share",
        "ln_density",
        "distance_to_boston_miles",
        "housing_age_2024",
        "unemployment_rate",
    ]
    expanded = _sample(work, expanded_cols)
    expanded_fit, x_exp = _fit_ols(
        expanded["ln_rent"],
        expanded[
            [
                "ln_income",
                "rental_vacancy_rate",
                "permits_per_1k_beginning_stock",
                "renter_share",
                "ln_population",
                "bachelors_or_higher_share",
                "ln_density",
                "distance_to_boston_miles",
                "housing_age_2024",
                "unemployment_rate",
            ]
        ],
    )

    w = pd.to_numeric(sample["renter_occupied"], errors="coerce")
    x_w = sm.add_constant(sample[["ln_income", "rental_vacancy_rate", "permits_per_1k_units_2024", "renter_share", "ln_population"]])
    wls = sm.WLS(sample["ln_rent"], x_w, weights=w).fit(cov_type="HC3")

    county = pd.get_dummies(sample["county_fips"], prefix="county", drop_first=True, dtype=float)
    x_fe = pd.concat(
        [sample[["ln_income", "rental_vacancy_rate", "permits_per_1k_units_2024", "renter_share", "ln_population"]], county],
        axis=1,
    )
    county_fit, _ = _fit_ols(sample["ln_rent"], x_fe)

    quantiles = {}
    x_q = sm.add_constant(sample[["ln_income", "rental_vacancy_rate", "permits_per_1k_units_2024", "renter_share", "ln_population"]])
    for q in (0.25, 0.50, 0.75):
        qfit = QuantReg(sample["ln_rent"], x_q).fit(q=q)
        quantiles[str(q)] = {
            "nobs": int(qfit.nobs),
            "coefficients": _coef_table(qfit),
        }

    return {
        "simple_linear": _model_payload("Simple linear rent on income, HC3", simple, "Levels specification."),
        "multiple_linear": _model_payload("Multiple linear rent model, HC3", multiple, "Levels specification with housing controls."),
        "log_log_baseline": _model_payload("Baseline log-log OLS, HC3", loglog, "Dependent variable ln(median gross rent)."),
        "semilog": _model_payload("Semi-log: ln(rent) on income levels, HC3", semilog, "Semi-log specification."),
        "expanded_controls": _model_payload(
            "Expanded log-log OLS, HC3",
            expanded_fit,
            "Adds education, density, distance to Boston, housing age, and unemployment.",
        ),
        "wls_renter_weighted": _model_payload("WLS weighted by renter-occupied units, HC3", wls, "Weights equal ACS renter-occupied units."),
        "county_fixed_effects": _model_payload("County fixed effects, HC3", county_fit, "Fourteen Massachusetts counties; one county omitted."),
        "quantile_regression": quantiles,
        "baseline_diagnostics": diagnostics(loglog, x_log, sample["name"]),
        "expanded_diagnostics": diagnostics(expanded_fit, x_exp, expanded["name"]),
    }


def _fd_sample(latest: pd.DataFrame, earlier: pd.DataFrame) -> pd.DataFrame:
    cols = ["geoid", "median_gross_rent", "median_hh_income", "rental_vacancy_rate", "renter_share", "population", "renter_occupied", "median_gross_rent_cv", "median_hh_income_cv", "name", "county_fips"]
    a = latest[cols].copy()
    b = earlier[["geoid", "median_gross_rent", "median_hh_income", "rental_vacancy_rate", "renter_share", "population"]].copy()
    merged = a.merge(b, on="geoid", suffixes=("", "_earlier"))
    out = pd.DataFrame({"geoid": merged["geoid"], "name": merged["name"], "county_fips": merged["county_fips"]})
    out["d_ln_rent"] = np.log(pd.to_numeric(merged["median_gross_rent"], errors="coerce")) - np.log(pd.to_numeric(merged["median_gross_rent_earlier"], errors="coerce"))
    out["d_ln_income"] = np.log(pd.to_numeric(merged["median_hh_income"], errors="coerce")) - np.log(pd.to_numeric(merged["median_hh_income_earlier"], errors="coerce"))
    out["d_vacancy"] = pd.to_numeric(merged["rental_vacancy_rate"], errors="coerce") - pd.to_numeric(merged["rental_vacancy_rate_earlier"], errors="coerce")
    out["d_renter_share"] = pd.to_numeric(merged["renter_share"], errors="coerce") - pd.to_numeric(merged["renter_share_earlier"], errors="coerce")
    out["d_ln_population"] = np.log(pd.to_numeric(merged["population"], errors="coerce")) - np.log(pd.to_numeric(merged["population_earlier"], errors="coerce"))
    out["renter_occupied"] = pd.to_numeric(merged["renter_occupied"], errors="coerce")
    out["rent_cv"] = pd.to_numeric(merged["median_gross_rent_cv"], errors="coerce")
    out["income_cv"] = pd.to_numeric(merged["median_hh_income_cv"], errors="coerce")
    out["rent_latest"] = pd.to_numeric(merged["median_gross_rent"], errors="coerce")
    out["income_latest"] = pd.to_numeric(merged["median_hh_income"], errors="coerce")
    out["rent_earlier"] = pd.to_numeric(merged["median_gross_rent_earlier"], errors="coerce")
    out["income_earlier"] = pd.to_numeric(merged["median_hh_income_earlier"], errors="coerce")
    return out.dropna(subset=["d_ln_rent", "d_ln_income", "d_vacancy", "d_renter_share", "d_ln_population"])


def first_difference_investigation(latest: pd.DataFrame, earlier: pd.DataFrame) -> dict[str, Any]:
    fd = _fd_sample(latest, earlier)
    y = fd["d_ln_rent"]
    x = fd[["d_ln_income", "d_vacancy", "d_renter_share", "d_ln_population"]]
    base, _ = _fit_ols(y, x)

    # signal vs MOE noise: compare within variance of ln income to typical MOE-implied noise
    income_cv = fd["income_cv"].dropna()
    rent_cv = fd["rent_cv"].dropna()
    signal_income = float(fd["d_ln_income"].var(ddof=1))
    # Approximate measurement-error variance for ln income: CV^2 for each period, sum if independent
    moe_noise = float((income_cv**2).mean() * 2) if not income_cv.empty else None

    precise = fd[(fd["rent_cv"] < 0.10) & (fd["income_cv"] < 0.10)]
    precise_fit = None
    if len(precise) >= 30:
        precise_fit, _ = _fit_ols(precise["d_ln_rent"], precise[["d_ln_income", "d_vacancy", "d_renter_share", "d_ln_population"]])

    w = fd["renter_occupied"]
    x_w = sm.add_constant(x)
    wls = sm.WLS(y, x_w, weights=w).fit(cov_type="HC3")

    # two-way FE via demeaning is equivalent to FD with two periods plus a common time effect already in the intercept
    return {
        "baseline_first_difference": _model_payload("First-difference panel, HC3", base, "Two-period municipality FE equivalent."),
        "signal_variance_d_ln_income": json_ready(signal_income),
        "approx_moe_noise_variance_ln_income": json_ready(moe_noise),
        "mean_income_cv": json_ready(float(income_cv.mean()) if not income_cv.empty else None),
        "mean_rent_cv": json_ready(float(rent_cv.mean()) if not rent_cv.empty else None),
        "high_precision_subsample": None
        if precise_fit is None
        else _model_payload("FD on rent and income CV < 10%, HC3", precise_fit, "High-precision subsample."),
        "high_precision_n": int(len(precise)),
        "renter_weighted_fd": _model_payload("Renter-weighted first differences, HC3", wls, "WLS first differences."),
        "takeaway": (
            "The first-difference coefficient on Δln(income) is estimated with a wide HC3 interval. "
            "ACS 5-year margins of error imply non-trivial measurement noise in both period incomes, "
            "and the within-municipality income change has limited independent variation after differencing. "
            "The high-precision and renter-weighted re-estimates are reported so the insignificance can be "
            "judged against those alternatives. None of these specifications identifies a causal income effect."
        ),
    }


def run_robustness(df: pd.DataFrame, latest: pd.DataFrame, earlier: pd.DataFrame) -> dict[str, Any]:
    work = df.copy()
    work["ln_rent"] = np.log(pd.to_numeric(work["median_gross_rent"], errors="coerce"))
    work["ln_income"] = np.log(pd.to_numeric(work["median_hh_income"], errors="coerce"))
    work["ln_income_sq"] = work["ln_income"] ** 2
    work["ln_population"] = np.log(pd.to_numeric(work["population"], errors="coerce"))
    numeric_cols = [
        "ln_rent",
        "ln_income",
        "rental_vacancy_rate",
        "permits_per_1k_units_2024",
        "renter_share",
        "ln_population",
        "median_gross_rent",
        "median_gross_rent_cv",
        "renter_occupied",
        "permits_per_1k_beginning_stock",
    ]
    sample = _sample(work, numeric_cols)
    xvars = ["ln_income", "rental_vacancy_rate", "permits_per_1k_units_2024", "renter_share", "ln_population"]

    def fit_on(frame: pd.DataFrame, extra: list[str] | None = None, weights=None):
        xs = xvars + (extra or [])
        if weights is None:
            result, _ = _fit_ols(frame["ln_rent"], frame[xs])
        else:
            x_const = sm.add_constant(frame[xs])
            result = sm.WLS(frame["ln_rent"], x_const, weights=weights).fit(cov_type="HC3")
        return _model_payload("robustness", result, "")

    unweighted = fit_on(sample)
    wls = fit_on(sample, weights=sample["renter_occupied"])
    no_boston = fit_on(sample[sample["name"] != "Boston"])
    cutoff = sample["median_gross_rent"].quantile(0.95)
    no_top = fit_on(sample[sample["median_gross_rent"] < cutoff])
    low_cv = fit_on(sample[sample["median_gross_rent_cv"] < 0.15])
    nonlinear = fit_on(sample, extra=["ln_income_sq"])
    beginning = fit_on(
        sample.drop(columns=["permits_per_1k_units_2024"]).rename(columns={"permits_per_1k_beginning_stock": "permits_per_1k_units_2024"})
    )

    loco = []
    for county, _group in sample.groupby("county_fips"):
        rest = sample[sample["county_fips"] != county]
        fit = fit_on(rest)
        income = next(row for row in fit["coefficients"] if row["term"] == "ln_income")
        loco.append(
            {
                "excluded_county_fips": str(county),
                "nobs": fit["nobs"],
                "ln_income_coef": income["coef"],
                "ln_income_se": income["std_err"],
                "ci95_low": income["ci95_low"],
                "ci95_high": income["ci95_high"],
            }
        )

    # bootstrap
    rng = np.random.default_rng(42)
    boots = []
    x_const = sm.add_constant(sample[xvars])
    y = sample["ln_rent"].to_numpy()
    X = x_const.to_numpy()
    n = len(sample)
    for _ in range(1000):
        idx = rng.integers(0, n, n)
        beta = np.linalg.lstsq(X[idx], y[idx], rcond=None)[0]
        boots.append(beta[1])  # ln_income after const
    boots = np.asarray(boots)
    bootstrap = {
        "term": "ln_income",
        "n_resamples": 1000,
        "seed": 42,
        "ci95_low": json_ready(np.quantile(boots, 0.025)),
        "ci95_high": json_ready(np.quantile(boots, 0.975)),
        "mean": json_ready(boots.mean()),
    }

    return {
        "unweighted_ols": unweighted,
        "wls_renter_weighted": wls,
        "excluding_boston": no_boston,
        "excluding_top_5pct_rent": {**no_top, "rent_cutoff": json_ready(cutoff)},
        "excluding_rent_cv_ge_15pct": low_cv,
        "nonlinear_income": nonlinear,
        "permits_beginning_stock": beginning,
        "leave_one_county_out": loco,
        "bootstrap_ln_income": bootstrap,
        "first_difference_investigation": first_difference_investigation(latest, earlier),
    }
