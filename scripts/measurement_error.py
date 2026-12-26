"""ACS measurement-error reliability ratios, Monte Carlo propagation, and SIMEX."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm

from scripts.utils import json_ready


def _se(moe: pd.Series) -> pd.Series:
    return pd.to_numeric(moe, errors="coerce") / 1.645


def reliability_ratio(observed: pd.Series, noise_var: pd.Series) -> dict[str, Any]:
    obs = pd.to_numeric(observed, errors="coerce")
    noise = pd.to_numeric(noise_var, errors="coerce")
    mask = obs.notna() & noise.notna()
    obs = obs[mask]
    noise = noise[mask]
    var_obs = float(obs.var(ddof=1))
    var_noise = float(noise.mean())
    lam = None if var_obs == 0 else 1.0 - var_noise / var_obs
    return {
        "n": int(mask.sum()),
        "var_observed": json_ready(var_obs),
        "mean_noise_variance": json_ready(var_noise),
        "reliability_ratio": json_ready(lam),
    }


def _ols_income_coef(ln_rent: np.ndarray, ln_income: np.ndarray) -> float:
    x = sm.add_constant(ln_income)
    return float(sm.OLS(ln_rent, x).fit().params[1])


def run_measurement_error(latest: pd.DataFrame, earlier: pd.DataFrame) -> dict[str, Any]:
    cur = latest.copy()
    prev = earlier[["geoid", "median_renter_hh_income", "median_renter_hh_income_moe", "median_gross_rent", "median_gross_rent_moe"]].copy()
    prev = prev.rename(
        columns={
            "median_renter_hh_income": "median_renter_hh_income_earlier",
            "median_renter_hh_income_moe": "median_renter_hh_income_moe_earlier",
            "median_gross_rent": "median_gross_rent_earlier",
            "median_gross_rent_moe": "median_gross_rent_moe_earlier",
        }
    )
    drop_cols = [c for c in prev.columns if c != "geoid" and c in cur.columns]
    merged = cur.drop(columns=drop_cols).merge(prev, on="geoid", how="left")

    rent = pd.to_numeric(merged["median_gross_rent"], errors="coerce")
    rent_se = _se(merged["median_gross_rent_moe"])
    renter = pd.to_numeric(merged["median_renter_hh_income"], errors="coerce")
    renter_se = _se(merged["median_renter_hh_income_moe"])
    ln_rent = np.log(rent)
    ln_renter = np.log(renter)
    # Delta-method SE for ln(x) is approximately SE(x)/x.
    ln_rent_noise = (rent_se / rent) ** 2
    ln_renter_noise = (renter_se / renter) ** 2

    renter_prev = pd.to_numeric(merged["median_renter_hh_income_earlier"], errors="coerce")
    renter_se_prev = _se(merged["median_renter_hh_income_moe_earlier"])
    d_ln_renter = np.log(renter) - np.log(renter_prev)
    d_noise = (renter_se / renter) ** 2 + (renter_se_prev / renter_prev) ** 2

    cv_renter = (renter_se / renter)
    high = (cv_renter < 0.10) & ((rent_se / rent) < 0.10)

    hh = pd.to_numeric(merged["median_hh_income"], errors="coerce")
    hh_se = _se(merged["median_hh_income_moe"])
    ln_hh = np.log(hh)
    ln_hh_noise = (hh_se / hh) ** 2

    ratios = {
        "ln_median_household_income_B19013_2024": reliability_ratio(ln_hh, ln_hh_noise),
        "ln_median_renter_income_2024": reliability_ratio(ln_renter, ln_renter_noise),
        "ln_median_gross_rent_2024": reliability_ratio(ln_rent, ln_rent_noise),
        "delta_ln_median_renter_income": reliability_ratio(d_ln_renter, d_noise),
        "ln_median_renter_income_cv_lt_10": reliability_ratio(ln_renter[high], ln_renter_noise[high]),
        "delta_ln_median_renter_income_cv_lt_10": reliability_ratio(d_ln_renter[high], d_noise[high]),
    }

    sample = merged.loc[ln_rent.notna() & ln_renter.notna() & ln_rent_noise.notna() & ln_renter_noise.notna()].copy()
    y = np.log(pd.to_numeric(sample["median_gross_rent"], errors="coerce").to_numpy())
    x = np.log(pd.to_numeric(sample["median_renter_hh_income"], errors="coerce").to_numpy())
    se_y = (_se(sample["median_gross_rent_moe"]) / pd.to_numeric(sample["median_gross_rent"], errors="coerce")).to_numpy()
    se_x = (_se(sample["median_renter_hh_income_moe"]) / pd.to_numeric(sample["median_renter_hh_income"], errors="coerce")).to_numpy()
    baseline = _ols_income_coef(y, x)

    rng = np.random.default_rng(42)
    draws = []
    for _ in range(1000):
        y_p = y + rng.normal(0.0, se_y)
        x_p = x + rng.normal(0.0, se_x)
        draws.append(_ols_income_coef(y_p, x_p))
    draws = np.asarray(draws)

    simex = _simex(y, x, se_y, se_x, seed=42)
    hh_sample = merged.loc[ln_rent.notna() & ln_hh.notna() & ln_rent_noise.notna() & ln_hh_noise.notna()].copy()
    y_hh = np.log(pd.to_numeric(hh_sample["median_gross_rent"], errors="coerce").to_numpy())
    x_hh = np.log(pd.to_numeric(hh_sample["median_hh_income"], errors="coerce").to_numpy())
    se_y_hh = (_se(hh_sample["median_gross_rent_moe"]) / pd.to_numeric(hh_sample["median_gross_rent"], errors="coerce")).to_numpy()
    se_x_hh = (_se(hh_sample["median_hh_income_moe"]) / pd.to_numeric(hh_sample["median_hh_income"], errors="coerce")).to_numpy()
    simex_hh = _simex(y_hh, x_hh, se_y_hh, se_x_hh, seed=42)
    simex_hh["income_measure"] = "median household income, ACS table B19013"
    simex_hh["regression"] = "bivariate log-log: ln(median gross rent) on ln(median household income)"
    simex["income_measure"] = "median renter household income, ACS table B25119"
    simex["regression"] = "bivariate log-log: ln(median gross rent) on ln(median renter household income)"
    # First-difference SIMEX on towns with both vintages.
    fd = merged.dropna(
        subset=[
            "median_gross_rent",
            "median_gross_rent_earlier",
            "median_renter_hh_income",
            "median_renter_hh_income_earlier",
            "median_gross_rent_moe",
            "median_gross_rent_moe_earlier",
            "median_renter_hh_income_moe",
            "median_renter_hh_income_moe_earlier",
        ]
    ).copy()
    dy = np.log(fd["median_gross_rent"].astype(float)) - np.log(fd["median_gross_rent_earlier"].astype(float))
    dx = np.log(fd["median_renter_hh_income"].astype(float)) - np.log(fd["median_renter_hh_income_earlier"].astype(float))
    se_dy = np.sqrt(
        (_se(fd["median_gross_rent_moe"]) / fd["median_gross_rent"].astype(float)) ** 2
        + (_se(fd["median_gross_rent_moe_earlier"]) / fd["median_gross_rent_earlier"].astype(float)) ** 2
    ).to_numpy()
    se_dx = np.sqrt(
        (_se(fd["median_renter_hh_income_moe"]) / fd["median_renter_hh_income"].astype(float)) ** 2
        + (_se(fd["median_renter_hh_income_moe_earlier"]) / fd["median_renter_hh_income_earlier"].astype(float)) ** 2
    ).to_numpy()
    simex_fd = _simex(dy.to_numpy(), dx.to_numpy(), se_dy, se_dx, seed=42)

    fd_ratio = ratios["delta_ln_median_renter_income"]["reliability_ratio"]
    return {
        "reliability_ratios": ratios,
        "cross_section_baseline_coef": json_ready(baseline),
        "monte_carlo": {
            "draws": 1000,
            "seed": 42,
            "mean_coef": json_ready(float(draws.mean())),
            "mean_attenuation": json_ready(float(baseline - draws.mean())),
            "p025": json_ready(float(np.quantile(draws, 0.025))),
            "p975": json_ready(float(np.quantile(draws, 0.975))),
            "note": "Intervals combine coefficient sampling variation from the perturbed ACS draws; they are not HC3 confidence intervals.",
        },
        "simex_cross_section": simex,
        "simex_cross_section_household_income_B19013": simex_hh,
        "income_measure_note": (
            "Bivariate SIMEX uses either median renter household income (B25119) or overall median "
            "household income (B19013). The primary multivariate log-log regressions use overall "
            "median household income (B19013) and are not the same specification as bivariate SIMEX."
        ),
        "simex_first_difference": {
            **simex_fd,
            "reliable_for_extrapolation": bool(fd_ratio is not None and fd_ratio >= 0.5),
            "flag": (
                "First-difference reliability is too low for SIMEX extrapolation to be treated as reliable."
                if fd_ratio is None or fd_ratio < 0.5
                else "First-difference reliability is high enough for a cautious SIMEX reading."
            ),
        },
        "method_notes": [
            "SE = MOE / 1.645. The delta-method SE for ln(x) is SE(x) / x.",
            "Reliability ratio lambda = 1 - mean(noise variance) / variance(observed).",
            "SIMEX follows Cook and Stefanski (1994): add noise at multipliers zeta and extrapolate the quadratic fit to zeta = -1.",
        ],
    }


def _simex(y: np.ndarray, x: np.ndarray, se_y: np.ndarray, se_x: np.ndarray, seed: int) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    zetas = [0.0, 0.5, 1.0, 1.5, 2.0]
    means = []
    for zeta in zetas:
        coefs = []
        reps = 1 if zeta == 0 else 200
        for _ in range(reps):
            if zeta == 0:
                coefs.append(_ols_income_coef(y, x))
            else:
                y_p = y + rng.normal(0.0, np.sqrt(zeta) * se_y)
                x_p = x + rng.normal(0.0, np.sqrt(zeta) * se_x)
                coefs.append(_ols_income_coef(y_p, x_p))
        means.append(float(np.mean(coefs)))
    # Quadratic extrapolation to zeta = -1.
    coefs_poly = np.polyfit(zetas, means, deg=2)
    extrapolated = float(np.polyval(coefs_poly, -1.0))
    return {
        "seed": seed,
        "draws_per_zeta": 200,
        "zeta": zetas,
        "mean_coef": [json_ready(v) for v in means],
        "extrapolated_zeta_minus_1": json_ready(extrapolated),
        "naive_coef": json_ready(means[0]),
    }
