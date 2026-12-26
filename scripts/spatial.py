"""Queen-contiguity spatial weights, Moran's I, LISA, SAR, and SEM."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import optimize

from scripts.geo_metrics import haversine_miles
from scripts.utils import json_ready


def build_queen_weights(geojson_path: Path, geoids: list[str]) -> dict[str, Any]:
    import geopandas as gpd

    gdf = gpd.read_file(geojson_path)
    gdf["geoid"] = gdf["geoid"].astype(str).str.zfill(10)
    gdf = gdf.set_index("geoid").loc[geoids]
    n = len(geoids)
    W = np.zeros((n, n))
    geoms = list(gdf.geometry)
    isolated = []
    fallback = []
    for i, geom in enumerate(geoms):
        neighbors = []
        for j, other in enumerate(geoms):
            if i == j:
                continue
            if geom.touches(other) or geom.intersects(other):
                # intersects includes shared boundary; exclude pure point? queen includes vertex contact
                if geom.touches(other) or geom.intersection(other).length > 0 or geom.intersects(other):
                    neighbors.append(j)
        if not neighbors:
            isolated.append(geoids[i])
            # nearest-neighbor fallback by centroid distance
            ci = geom.centroid
            best_j = None
            best_d = None
            for j, other in enumerate(geoms):
                if i == j:
                    continue
                cj = other.centroid
                d = haversine_miles(ci.y, ci.x, cj.y, cj.x)
                if best_d is None or d < best_d:
                    best_d = d
                    best_j = j
            if best_j is not None:
                neighbors = [best_j]
                fallback.append(
                    {
                        "geoid": geoids[i],
                        "neighbor_geoid": geoids[best_j],
                        "distance_miles": best_d,
                        "method": "nearest_centroid_fallback",
                    }
                )
        for j in neighbors:
            W[i, j] = 1.0
    # row-standardize
    row_sums = W.sum(axis=1)
    for i in range(n):
        if row_sums[i] > 0:
            W[i, :] = W[i, :] / row_sums[i]
    return {
        "geoids": geoids,
        "W": W,
        "n": n,
        "isolated_before_fallback": isolated,
        "fallback_links": fallback,
        "row_standardized": True,
        "contiguity": "queen",
    }


def _moran_stat(z: np.ndarray, W: np.ndarray) -> float:
    n = len(z)
    s0 = W.sum()
    denom = float(z @ z)
    if denom == 0 or s0 == 0:
        return float("nan")
    return float((n / s0) * (z @ (W @ z)) / denom)


def global_moran(values: np.ndarray, W: np.ndarray, permutations: int = 999, seed: int = 42) -> dict[str, Any]:
    # Caller drops missing values before Moran calculations.
    x = values.astype(float)
    z = x - x.mean()
    observed = _moran_stat(z, W)
    rng = np.random.default_rng(seed)
    count = 0
    sims = []
    for _ in range(permutations):
        zp = rng.permutation(z)
        stat = _moran_stat(zp, W)
        sims.append(stat)
        if abs(stat) >= abs(observed):
            count += 1
    p_value = (count + 1) / (permutations + 1)
    return {
        "I": json_ready(observed),
        "p_value_permutation": json_ready(p_value),
        "permutations": permutations,
        "seed": seed,
        "n": int(len(values)),
        "expected_I_approx": json_ready(-1 / (len(values) - 1)),
    }


def local_moran(values: np.ndarray, W: np.ndarray, geoids: list[str], names: list[str], permutations: int = 999, seed: int = 42) -> list[dict[str, Any]]:
    x = values.astype(float)
    z = x - x.mean()
    m2 = float(z @ z) / len(z)
    lag = W @ z
    local = z * lag / m2 if m2 else np.zeros_like(z)
    rng = np.random.default_rng(seed)
    pvals = np.ones(len(z))
    for i in range(len(z)):
        count = 0
        for _ in range(permutations):
            others = np.delete(z, i)
            drawn = rng.choice(others, size=len(z) - 1, replace=False)
            zp = np.empty_like(z)
            zp[i] = z[i]
            zp[np.arange(len(z)) != i] = drawn
            m2p = float(zp @ zp) / len(zp)
            stat = zp[i] * (W[i] @ zp) / m2p if m2p else 0.0
            if abs(stat) >= abs(local[i]):
                count += 1
        pvals[i] = (count + 1) / (permutations + 1)
    rows = []
    for i, geoid in enumerate(geoids):
        if pvals[i] >= 0.05:
            cluster = "Not Significant"
        elif z[i] > 0 and lag[i] > 0:
            cluster = "High-High"
        elif z[i] < 0 and lag[i] < 0:
            cluster = "Low-Low"
        elif z[i] > 0 and lag[i] < 0:
            cluster = "High-Low"
        else:
            cluster = "Low-High"
        rows.append(
            {
                "geoid": geoid,
                "name": names[i],
                "local_I": json_ready(local[i]),
                "p_value": json_ready(pvals[i]),
                "cluster": cluster,
                "z": json_ready(z[i]),
                "spatial_lag_z": json_ready(lag[i]),
            }
        )
    return rows


def _ols_fit(y: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    resid = y - X @ beta
    sigma2 = float(resid @ resid / len(y))
    return beta, resid, sigma2


def fit_sar(y: np.ndarray, X: np.ndarray, W: np.ndarray) -> dict[str, Any]:
    n = len(y)

    def nll(rho_arr: np.ndarray) -> float:
        rho = float(rho_arr[0])
        A = np.eye(n) - rho * W
        sign, logdet = np.linalg.slogdet(A)
        if sign <= 0:
            return 1e12
        Ay = A @ y
        _, resid, sigma2 = _ols_fit(Ay, X)
        if sigma2 <= 0:
            return 1e12
        ll = -0.5 * n * np.log(2 * np.pi) - 0.5 * n * np.log(sigma2) + logdet - 0.5 * n
        return -ll

    opt = optimize.minimize_scalar(lambda r: nll(np.array([r])), bounds=(-0.99, 0.99), method="bounded")
    rho = float(opt.x)
    A = np.eye(n) - rho * W
    Ay = A @ y
    beta, resid, sigma2 = _ols_fit(Ay, X)
    sign, logdet = np.linalg.slogdet(A)
    ll = -0.5 * n * np.log(2 * np.pi) - 0.5 * n * np.log(sigma2) + logdet - 0.5 * n
    k = X.shape[1] + 2
    aic = 2 * k - 2 * ll
    return {
        "rho": json_ready(rho),
        "coefficients": [json_ready(b) for b in beta],
        "log_likelihood": json_ready(ll),
        "aic": json_ready(aic),
        "sigma2": json_ready(sigma2),
        "success": bool(opt.success),
    }


def fit_sem(y: np.ndarray, X: np.ndarray, W: np.ndarray) -> dict[str, Any]:
    n = len(y)

    def nll(lam: float) -> float:
        A = np.eye(n) - lam * W
        sign, logdet = np.linalg.slogdet(A)
        if sign <= 0:
            return 1e12
        ys = A @ y
        Xs = A @ X
        _, resid, sigma2 = _ols_fit(ys, Xs)
        if sigma2 <= 0:
            return 1e12
        ll = -0.5 * n * np.log(2 * np.pi) - 0.5 * n * np.log(sigma2) + logdet - 0.5 * n
        return -ll

    opt = optimize.minimize_scalar(nll, bounds=(-0.99, 0.99), method="bounded")
    lam = float(opt.x)
    A = np.eye(n) - lam * W
    ys = A @ y
    Xs = A @ X
    beta, resid, sigma2 = _ols_fit(ys, Xs)
    sign, logdet = np.linalg.slogdet(A)
    ll = -0.5 * n * np.log(2 * np.pi) - 0.5 * n * np.log(sigma2) + logdet - 0.5 * n
    k = X.shape[1] + 2
    aic = 2 * k - 2 * ll
    return {
        "lambda": json_ready(lam),
        "coefficients": [json_ready(b) for b in beta],
        "log_likelihood": json_ready(ll),
        "aic": json_ready(aic),
        "sigma2": json_ready(sigma2),
        "success": bool(opt.success),
    }


def run_spatial_analysis(df: pd.DataFrame, geojson_path: Path, residuals: pd.Series | None = None) -> dict[str, Any]:
    work = df.dropna(subset=["median_gross_rent", "median_hh_income", "rental_vacancy_rate", "population"]).copy()
    work["geoid"] = work["geoid"].astype(str).str.zfill(10)
    geoids = work["geoid"].tolist()
    weights = build_queen_weights(geojson_path, geoids)
    W = weights["W"]
    y = np.log(work["median_gross_rent"].astype(float).to_numpy())
    moran_y = global_moran(y, W)
    lisa = local_moran(y, W, geoids, work["name"].tolist())
    X = np.column_stack(
        [
            np.ones(len(work)),
            np.log(work["median_hh_income"].astype(float)),
            work["rental_vacancy_rate"].astype(float),
            np.log(work["population"].astype(float)),
        ]
    )
    beta, resid, sigma2 = _ols_fit(y, X)
    moran_resid = global_moran(resid, W)
    sar = fit_sar(y, X, W)
    sem = fit_sem(y, X, W)
    sar["coefficient_names"] = ["const", "ln_income", "vacancy", "ln_population"]
    sem["coefficient_names"] = ["const", "ln_income", "vacancy", "ln_population"]
    return {
        "n": len(work),
        "weights": {
            "n": weights["n"],
            "isolated_before_fallback": weights["isolated_before_fallback"],
            "fallback_links": weights["fallback_links"],
            "contiguity": weights["contiguity"],
            "row_standardized": True,
        },
        "moran_ln_rent": moran_y,
        "moran_ols_residuals": moran_resid,
        "lisa": lisa,
        "ols_spatial_sample": {
            "coefficients": [json_ready(b) for b in beta],
            "coefficient_names": ["const", "ln_income", "vacancy", "ln_population"],
            "sigma2": json_ready(sigma2),
        },
        "sar": sar,
        "sem": sem,
        "notes": [
            "Queen contiguity is computed from TIGER polygons. Towns with no shared boundary receive a documented nearest-centroid neighbor.",
            "HC3 standard errors do not remove spatial autocorrelation in residuals; Moran's I on residuals is reported for that reason.",
            "SAR and SEM are estimated by exact log-determinant maximum likelihood.",
        ],
    }


def weights_matrix_summary(path: Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}
