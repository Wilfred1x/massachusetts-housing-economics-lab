"""Fetch and simplify the official Census cartographic county-subdivision shapefile."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

from scripts.config import N_MUNICIPALITIES, PROCESSED_DIR, RAW_DIR, TIGER_URL, WEB_PUBLIC_DATA
from scripts.utils import download


def fetch_geojson(simplify_tolerance: float = 0.0008) -> Path:
    dest_zip = RAW_DIR / "cb_2024_25_cousub_500k.zip"
    download(TIGER_URL, dest_zip)
    extract_dir = RAW_DIR / "tiger_cousub"
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest_zip) as archive:
        archive.extractall(extract_dir)

    import geopandas as gpd

    shp = extract_dir / "cb_2024_25_cousub_500k.shp"
    gdf = gpd.read_file(shp)
    if len(gdf) != N_MUNICIPALITIES:
        raise RuntimeError(f"TIGER cousub count {len(gdf)} != {N_MUNICIPALITIES}")
    gdf = gdf.to_crs(epsg=4326)
    gdf["geometry"] = gdf.geometry.simplify(simplify_tolerance, preserve_topology=True)
    keep = gdf[["GEOID", "NAME", "NAMELSAD", "COUNTYFP", "NAMELSADCO", "ALAND", "AWATER", "geometry"]].copy()
    keep = keep.rename(
        columns={
            "GEOID": "geoid",
            "NAME": "name",
            "NAMELSAD": "namelsad",
            "COUNTYFP": "county_fips",
            "NAMELSADCO": "county_name",
            "ALAND": "aland",
            "AWATER": "awater",
        }
    )
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    WEB_PUBLIC_DATA.mkdir(parents=True, exist_ok=True)
    out = PROCESSED_DIR / "ma_municipalities.geojson"
    public_out = WEB_PUBLIC_DATA / "ma_municipalities.geojson"
    keep.to_file(out, driver="GeoJSON")
    # Re-write compact JSON to keep the file lightweight.
    payload = json.loads(out.read_text(encoding="utf-8"))
    compact = json.dumps(payload, separators=(",", ":"))
    out.write_text(compact, encoding="utf-8")
    public_out.write_text(compact, encoding="utf-8")
    size = out.stat().st_size
    if size > 400_000:
        if simplify_tolerance > 0.02:
            raise RuntimeError(f"GeoJSON still {size} bytes after simplification")
        return fetch_geojson(simplify_tolerance=simplify_tolerance * 1.5)
    return out
