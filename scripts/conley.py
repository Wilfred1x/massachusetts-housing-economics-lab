"""Conley (1999) spatial HAC standard errors with a Bartlett kernel."""

from __future__ import annotations

import numpy as np
import pandas as pd

from scripts.geo_metrics import haversine_miles
from scripts.utils import json_ready

KM_PER_MILE = 1.609344


def distance_matrix_km(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    n = len(lat)
    dist = np.zeros((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            miles = haversine_miles(float(lat[i]), float(lon[i]), float(lat[j]), float(lon[j]))
            dist[i, j] = dist[j, i] = miles * KM_PER_MILE
    return dist


def conley_covariance(x: np.ndarray, resid: np.ndarray, dist_km: np.ndarray, cutoff_km: float) -> np.ndarray:
    n, k = x.shape
    meat = np.zeros((k, k))
    for i in range(n):
        # Bartlett kernel; own observation always weight 1.
        weights = np.where(dist_km[i] < cutoff_km, 1.0 - dist_km[i] / cutoff_km, 0.0)
        weights[i] = 1.0
        score = x * resid[:, None]
        meat += np.outer(score[i], weights @ score)
    xtx_inv = np.linalg.pinv(x.T @ x)
    cov = xtx_inv @ meat @ xtx_inv
    # Numerical asymmetry can appear; keep the symmetric part.
    return 0.5 * (cov + cov.T)


def conley_se_table(result, lat: pd.Series, lon: pd.Series, cutoffs: tuple[float, ...] = (15.0, 30.0, 50.0)) -> dict:
    x = np.asarray(result.model.exog, dtype=float)
    resid = np.asarray(result.resid, dtype=float)
    dist = distance_matrix_km(lat.to_numpy(dtype=float), lon.to_numpy(dtype=float))
    names = list(result.model.exog_names)
    out = {}
    for cutoff in cutoffs:
        cov = conley_covariance(x, resid, dist, cutoff)
        se = np.sqrt(np.clip(np.diag(cov), 0, None))
        eig = np.linalg.eigvalsh(cov)
        rows = []
        for i, name in enumerate(names):
            coef = float(result.params.iloc[i] if hasattr(result.params, "iloc") else result.params[i])
            rows.append(
                {
                    "term": str(name),
                    "coef": json_ready(coef),
                    "conley_se": json_ready(se[i]),
                    "ci95_low": json_ready(coef - 1.96 * se[i]),
                    "ci95_high": json_ready(coef + 1.96 * se[i]),
                }
            )
        out[f"{int(cutoff)}km"] = {
            "cutoff_km": cutoff,
            "kernel": "Bartlett",
            "coefficients": rows,
            "min_eigenvalue": json_ready(float(eig.min())),
            "positive_definite": bool(eig.min() > 0),
        }
    return out
