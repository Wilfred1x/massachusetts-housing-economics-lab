"""Fetch ACS 5-year estimates for all Massachusetts county subdivisions.

Primary sources, in order:
1. U.S. Census Bureau ACS 5-Year API, if CENSUS_API_KEY is set.
2. Official ACS table-based summary files on www2.census.gov (2022+).
3. Official data.census.gov table access API (used for 2019, when table-based
   summary files were not published).

The Census Data API began requiring a key; this module never invents values
when a source is unavailable.
"""

from __future__ import annotations

import os
from io import StringIO
from typing import Any

import pandas as pd

from scripts.config import ACS_TABLES, RAW_DIR, STATE_FIPS
from scripts.utils import download, get_json, to_number

CENSUS_API = "https://api.census.gov/data/{year}/acs/acs5"
TABLE_SF = (
    "https://www2.census.gov/programs-surveys/acs/summary_file/{year}/"
    "table-based-SF/data/5YRData/acsdt5y{year}-{table}.dat"
)
DATA_CENSUS_GOV = (
    "https://data.census.gov/api/access/data/table?id=ACSDT5Y{year}.{table}"
    "&g=040XX00US25$0600000"
)


def _table_variables(table: str) -> list[str]:
    """Return estimate and MOE variable names used by the Census API."""
    # Variable lists are table-specific; request the full group.
    return [f"group({table})"]


def _is_ma_municipality_geoid(geo_id: str) -> bool:
    if not geo_id:
        return False
    # County subdivision summary level is 060. Other summary levels can also
    # produce 10-digit identifiers that begin with state FIPS 25.
    if geo_id.startswith("060"):
        token = geo_id.split("US")[-1]
    elif len(geo_id) == 10:
        token = geo_id
    else:
        return False
    if len(token) != 10 or not token.startswith(STATE_FIPS):
        return False
    # Exclude "County subdivisions not defined" records (cousub FIPS 00000).
    if token.endswith("00000"):
        return False
    return True


def _geoid_from_any(geo_id: str, state: str | None = None, county: str | None = None,
                    cousub: str | None = None) -> str | None:
    if state and county and cousub:
        geoid = f"{state}{county}{cousub}"
        return geoid if _is_ma_municipality_geoid(geoid) else None
    if geo_id:
        token = geo_id.split("US")[-1]
        if _is_ma_municipality_geoid(token):
            return token
    return None


def _normalize_api_frame(rows: list[list[str]], year: int, table: str) -> pd.DataFrame:
    header = rows[0]
    records = []
    for raw in rows[1:]:
        item = dict(zip(header, raw, strict=False))
        geoid = _geoid_from_any(
            item.get("GEO_ID", ""),
            item.get("state"),
            item.get("county"),
            item.get("county subdivision"),
        )
        if geoid is None:
            continue
        rec: dict[str, Any] = {
            "geoid": geoid,
            "acs_name": item.get("NAME"),
            "acs_year": year,
        }
        for key, value in item.items():
            if key[:1] in {"B", "C"} and (key.endswith("E") or key.endswith("M")):
                rec[key] = to_number(value)
        records.append(rec)
    frame = pd.DataFrame.from_records(records)
    frame.attrs["source"] = f"census_api_{year}_{table}"
    return frame


def _fetch_census_api(year: int, table: str, api_key: str) -> pd.DataFrame | None:
    url = (
        f"{CENSUS_API.format(year=year)}"
        f"?get=NAME,group({table})"
        f"&for=county%20subdivision:*&in=state:{STATE_FIPS}&key={api_key}"
    )
    try:
        payload = get_json(url)
    except Exception:
        return None
    if not isinstance(payload, list) or len(payload) < 2:
        return None
    return _normalize_api_frame(payload, year, table)


def _sf_col_to_api(col: str) -> str:
    # B25064_E001 -> B25064_001E ; B25064_M001 -> B25064_001M
    if "_E" in col:
        table, num = col.split("_E")
        return f"{table}_{num}E"
    if "_M" in col:
        table, num = col.split("_M")
        return f"{table}_{num}M"
    return col


def _fetch_table_based_sf(year: int, table: str) -> pd.DataFrame | None:
    url = TABLE_SF.format(year=year, table=table.lower())
    dest = RAW_DIR / f"acsdt5y{year}-{table.lower()}.dat"
    try:
        download(url, dest)
    except Exception:
        return None
    text = dest.read_text(encoding="utf-8")
    raw = pd.read_csv(StringIO(text), sep="|", dtype=str)
    raw = raw[raw["GEO_ID"].map(_is_ma_municipality_geoid)].copy()
    records = []
    for row in raw.to_dict(orient="records"):
        geoid = _geoid_from_any(row["GEO_ID"])
        rec: dict[str, Any] = {"geoid": geoid, "acs_name": None, "acs_year": year}
        for key, value in row.items():
            if key == "GEO_ID":
                continue
            rec[_sf_col_to_api(key)] = to_number(value)
        records.append(rec)
    frame = pd.DataFrame.from_records(records)
    frame.attrs["source"] = f"acs_table_based_sf_{year}_{table}"
    frame.attrs["source_url"] = url
    return frame


def _fetch_data_census_gov(year: int, table: str) -> pd.DataFrame:
    url = DATA_CENSUS_GOV.format(year=year, table=table)
    payload = get_json(url)
    rows = payload["response"]["data"]
    header = rows[0]
    records = []
    for raw in rows[1:]:
        item = dict(zip(header, raw, strict=False))
        geoid = _geoid_from_any(item.get("GEO_ID", ""))
        if geoid is None:
            continue
        rec: dict[str, Any] = {
            "geoid": geoid,
            "acs_name": item.get("NAME"),
            "acs_year": year,
        }
        for key, value in item.items():
            if key[:1] in {"B", "C"} and (key.endswith("E") or key.endswith("M")):
                rec[key] = to_number(value)
        records.append(rec)
    frame = pd.DataFrame.from_records(records)
    frame.attrs["source"] = f"data_census_gov_{year}_{table}"
    frame.attrs["source_url"] = url
    return frame


def fetch_acs_table(year: int, table: str) -> pd.DataFrame:
    api_key = os.environ.get("CENSUS_API_KEY", "").strip()
    if api_key:
        frame = _fetch_census_api(year, table, api_key)
        if frame is not None and len(frame) == 351:
            return frame
    if year >= 2022:
        frame = _fetch_table_based_sf(year, table)
        if frame is not None and len(frame) == 351:
            return frame
    frame = _fetch_data_census_gov(year, table)
    if len(frame) != 351:
        raise RuntimeError(
            f"ACS {year} {table}: expected 351 municipalities, got {len(frame)}"
        )
    return frame


def fetch_acs_year(year: int) -> tuple[pd.DataFrame, dict[str, str]]:
    sources: dict[str, str] = {}
    merged: pd.DataFrame | None = None
    for table in ACS_TABLES:
        piece = fetch_acs_table(year, table)
        sources[table] = str(piece.attrs.get("source", "unknown"))
        keep_cols = [c for c in piece.columns if c not in {"acs_name", "acs_year"} or merged is None]
        piece = piece[keep_cols]
        if merged is None:
            merged = piece
        else:
            merged = merged.merge(piece.drop(columns=["acs_year"], errors="ignore"), on="geoid", how="outer")
    assert merged is not None
    merged["acs_year"] = year
    return merged, sources


def fetch_state_benchmarks(year: int) -> dict[str, Any]:
    """Fetch Massachusetts statewide ACS values for headline statistics."""
    tables = {
        "B25064": ["B25064_001E", "B25064_001M"],
        "B19013": ["B19013_001E", "B19013_001M"],
        "B25119": ["B25119_003E", "B25119_003M"],
        "B01003": ["B01003_001E", "B01003_001M"],
        "B11001": ["B11001_001E", "B11001_001M"],
        "B25001": ["B25001_001E", "B25001_001M"],
        "B25003": ["B25003_001E", "B25003_002E", "B25003_003E"],
    }
    out: dict[str, Any] = {"acs_year": year, "geography": "Massachusetts"}
    api_key = os.environ.get("CENSUS_API_KEY", "").strip()
    for table, variables in tables.items():
        fetched = False
        if api_key:
            url = (
                f"{CENSUS_API.format(year=year)}?get=NAME,{','.join(variables)}"
                f"&for=state:{STATE_FIPS}&key={api_key}"
            )
            try:
                payload = get_json(url)
                rec = dict(zip(payload[0], payload[1], strict=False))
                for var in variables:
                    out[var] = to_number(rec.get(var))
                fetched = True
            except Exception:
                fetched = False
        if not fetched and year >= 2022:
            url = TABLE_SF.format(year=year, table=table.lower())
            dest = RAW_DIR / f"acsdt5y{year}-{table.lower()}.dat"
            try:
                download(url, dest)
                raw = pd.read_csv(dest, sep="|", dtype=str)
                state_row = raw[raw["GEO_ID"] == "0400000US25"]
                if len(state_row) == 1:
                    row = state_row.iloc[0]
                    for var in variables:
                        sf_col = var[:-1].replace("_0", "_E0") if var.endswith("E") else var
                        # Convert API name B25064_001E to SF B25064_E001
                        if var.endswith("E"):
                            sf_col = f"{var[:-4]}E{var[-4:-1]}"
                        else:
                            sf_col = f"{var[:-4]}M{var[-4:-1]}"
                        out[var] = to_number(row.get(sf_col))
                    fetched = True
            except Exception:
                fetched = False
        if not fetched:
            url = (
                f"https://data.census.gov/api/access/data/table?id=ACSDT5Y{year}.{table}"
                f"&g=040XX00US25"
            )
            payload = get_json(url)
            rows = payload["response"]["data"]
            rec = dict(zip(rows[0], rows[1], strict=False))
            for var in variables:
                out[var] = to_number(rec.get(var))
    return out
