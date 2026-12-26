"""Fetch and parse Census Building Permits Survey annual place files for Massachusetts."""

from __future__ import annotations

import csv
from io import StringIO

import pandas as pd

from scripts.config import BPS_BASE_URL, RAW_DIR, STATE_FIPS
from scripts.utils import download, normalize_muni_name, to_number

# Annual place file columns after the two header rows (0-indexed).
# See Census BPS place ASCII documentation, Attachment B.


def fetch_bps_year(year: int) -> pd.DataFrame:
    filename = f"ne{year}a.txt"
    url = f"{BPS_BASE_URL}{filename}"
    dest = RAW_DIR / filename
    download(url, dest)
    text = dest.read_text(encoding="latin-1")
    lines = text.splitlines()
    # First two lines are headers; third is blank.
    data_lines = [ln for ln in lines[2:] if ln.strip()]
    reader = csv.reader(StringIO("\n".join(data_lines)))
    records = []
    for parts in reader:
        if len(parts) < 41:
            continue
        if parts[1].strip() != STATE_FIPS:
            continue
        county = parts[3].strip().zfill(3)
        mcd = parts[6].strip().zfill(5)
        place_fips = parts[5].strip().zfill(5)
        geoid_mcd = f"{STATE_FIPS}{county}{mcd}"
        rec = {
            "bps_year": year,
            "bps_id": parts[2].strip(),
            "county_fips": county,
            "fips_place": place_fips,
            "fips_mcd": mcd,
            "geoid_mcd": geoid_mcd,
            "bps_name": parts[16].strip(),
            "bps_name_norm": normalize_muni_name(parts[16]),
            "months_reported": to_number(parts[15]),
            "units_1_imputed": to_number(parts[18]),
            "units_2_imputed": to_number(parts[21]),
            "units_3_4_imputed": to_number(parts[24]),
            "units_5plus_imputed": to_number(parts[27]),
            "units_1_reported": to_number(parts[30]),
            "units_2_reported": to_number(parts[33]),
            "units_3_4_reported": to_number(parts[36]),
            "units_5plus_reported": to_number(parts[39]),
            "value_1_imputed": to_number(parts[19]),
            "value_2_imputed": to_number(parts[22]),
            "value_3_4_imputed": to_number(parts[25]),
            "value_5plus_imputed": to_number(parts[28]),
        }
        rec["units_total_imputed"] = _sum_units(
            rec["units_1_imputed"],
            rec["units_2_imputed"],
            rec["units_3_4_imputed"],
            rec["units_5plus_imputed"],
        )
        rec["units_total_reported"] = _sum_units(
            rec["units_1_reported"],
            rec["units_2_reported"],
            rec["units_3_4_reported"],
            rec["units_5plus_reported"],
        )
        records.append(rec)
    frame = pd.DataFrame.from_records(records)
    frame.attrs["source_url"] = url
    frame.attrs["n_rows"] = len(frame)
    return frame


def _sum_units(*values: float | None) -> float | None:
    if any(v is None for v in values):
        return None
    return float(sum(values))  # type: ignore[arg-type]


def match_bps_to_municipalities(
    bps: pd.DataFrame, municipalities: pd.DataFrame
) -> tuple[pd.DataFrame, dict]:
    """Match BPS permit offices to the 351 municipalities.

    Match order:
    1. Constructed 10-digit GEOID from state + county + MCD FIPS.
    2. Unique normalized name within the same county, documented as a name match.
    Unmatched municipalities remain missing (null), never filled with zeros.
    """
    muni = municipalities[["geoid", "name", "county_fips"]].copy()
    muni["name_norm"] = muni["name"].map(normalize_muni_name)
    bps = bps.copy()

    geoid_matches = bps[bps["geoid_mcd"].isin(set(muni["geoid"]))].copy()
    geoid_matches["geoid"] = geoid_matches["geoid_mcd"]
    geoid_matches["match_method"] = "fips_mcd"

    matched_geoids = set(geoid_matches["geoid"])
    remaining_bps = bps[~bps["geoid_mcd"].isin(matched_geoids)].copy()
    remaining_muni = muni[~muni["geoid"].isin(matched_geoids)].copy()

    name_rows = []
    used_bps = set()
    for muni_row in remaining_muni.itertuples(index=False):
        candidates = remaining_bps[
            (remaining_bps["county_fips"] == muni_row.county_fips)
            & (remaining_bps["bps_name_norm"] == muni_row.name_norm)
        ]
        if len(candidates) == 1:
            rec = candidates.iloc[0].to_dict()
            rec["geoid"] = muni_row.geoid
            rec["match_method"] = "county_normalized_name"
            name_rows.append(rec)
            used_bps.add(rec["geoid_mcd"])

    name_matches = pd.DataFrame(name_rows)
    matched = pd.concat([geoid_matches, name_matches], ignore_index=True)
    unmatched_muni = sorted(set(muni["geoid"]) - set(matched["geoid"]))
    unmatched_bps = remaining_bps[~remaining_bps["geoid_mcd"].isin(used_bps)]

    report = {
        "bps_rows": int(len(bps)),
        "fips_mcd_matches": int((matched["match_method"] == "fips_mcd").sum())
        if len(matched)
        else 0,
        "name_matches": int((matched["match_method"] == "county_normalized_name").sum())
        if len(matched)
        else 0,
        "matched_municipalities": int(matched["geoid"].nunique()) if len(matched) else 0,
        "unmatched_municipalities": unmatched_muni,
        "unmatched_bps_offices": unmatched_bps[
            ["geoid_mcd", "bps_name", "county_fips", "fips_mcd"]
        ].to_dict(orient="records")
        if len(unmatched_bps)
        else [],
        "name_match_pairs": matched.loc[
            matched["match_method"] == "county_normalized_name",
            ["geoid", "geoid_mcd", "bps_name"],
        ].to_dict(orient="records")
        if len(matched)
        else [],
    }
    return matched, report
