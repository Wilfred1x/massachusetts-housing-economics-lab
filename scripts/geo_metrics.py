"""Land area, density, centroids, and distance to Boston from TIGER polygons."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

from scripts.config import BOSTON_CITY_HALL, SQ_METERS_PER_SQ_MILE


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 3958.7613
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def municipal_geo_metrics(geojson_path: Path) -> pd.DataFrame:
    payload = json.loads(geojson_path.read_text(encoding="utf-8"))
    rows = []
    boston_lat, boston_lon = BOSTON_CITY_HALL
    for feat in payload["features"]:
        props = feat["properties"]
        geom = feat["geometry"]
        # Use a simple average of exterior ring coordinates as a reproducible centroid proxy
        # only if shapely is unavailable; prefer shapely centroid when installed.
        lon, lat = _centroid(geom)
        aland = props.get("aland")
        land_sq_miles = None if aland in (None, 0) else float(aland) / SQ_METERS_PER_SQ_MILE
        rows.append(
            {
                "geoid": props["geoid"],
                "centroid_lon": lon,
                "centroid_lat": lat,
                "land_sq_miles": land_sq_miles,
                "distance_to_boston_miles": haversine_miles(lat, lon, boston_lat, boston_lon),
            }
        )
    return pd.DataFrame(rows)


def _centroid(geom: dict) -> tuple[float, float]:
    try:
        from shapely.geometry import shape

        c = shape(geom).centroid
        return float(c.x), float(c.y)
    except Exception:
        coords = []
        if geom["type"] == "Polygon":
            coords = geom["coordinates"][0]
        elif geom["type"] == "MultiPolygon":
            coords = max(geom["coordinates"], key=lambda poly: len(poly[0]))[0]
        lon = sum(pt[0] for pt in coords) / len(coords)
        lat = sum(pt[1] for pt in coords) / len(coords)
        return lon, lat


def attach_geo_metrics(df: pd.DataFrame, metrics: pd.DataFrame) -> pd.DataFrame:
    out = df.merge(metrics, on="geoid", how="left")
    density = []
    for pop, area in zip(out["population"], out["land_sq_miles"], strict=False):
        if pop is None or area is None or pd.isna(pop) or pd.isna(area) or area == 0:
            density.append(None)
        else:
            density.append(float(pop) / float(area))
    out["population_density"] = density
    return out
