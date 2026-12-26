"""Fetch BLS CPI-U annual averages used for real-rent adjustments."""

from __future__ import annotations

import json

from scripts.config import CPI_SERIES_ID, RAW_DIR
from scripts.utils import SESSION

BLS_URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"


def fetch_cpi_annual(start_year: int = 2015, end_year: int = 2025) -> dict:
    """Return {year: annual_average} for CPI-U CUUR0000SA0.

    The unregistered BLS API allows a 10-year window, so requests are split.
    """
    cached = RAW_DIR / "bls_cpi_u_annual.json"
    annual: dict[int, float] = {}
    try:
        annual = _fetch_cpi_from_api(start_year, end_year)
    except Exception:
        if cached.exists():
            payload = json.loads(cached.read_text(encoding="utf-8"))
            annual = {int(k): float(v) for k, v in payload["annual_averages"].items()}
        else:
            raise
    dest = RAW_DIR / "bls_cpi_u_annual.json"
    dest.write_text(
        json.dumps(
            {
                "series_id": CPI_SERIES_ID,
                "description": (
                    "CPI-U, U.S. city average, all items, not seasonally adjusted, "
                    "annual averages (period M13)"
                ),
                "source_url": BLS_URL,
                "annual_averages": {str(k): v for k, v in sorted(annual.items())},
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return {
        "series_id": CPI_SERIES_ID,
        "annual_averages": annual,
        "source_url": BLS_URL,
    }


def _fetch_cpi_from_api(start_year: int, end_year: int) -> dict[int, float]:
    annual: dict[int, float] = {}
    year = start_year
    while year <= end_year:
        window_end = min(year + 9, end_year)
        payload = {
            "seriesid": [CPI_SERIES_ID],
            "startyear": str(year),
            "endyear": str(window_end),
            "annualaverage": True,
        }
        response = SESSION.post(BLS_URL, json=payload, timeout=60)
        response.raise_for_status()
        body = response.json()
        if body.get("status") != "REQUEST_SUCCEEDED":
            raise RuntimeError(f"BLS CPI request failed: {body}")
        series = body["Results"]["series"][0]["data"]
        for item in series:
            if item.get("period") == "M13":
                annual[int(item["year"])] = float(item["value"])
        year = window_end + 1
    if not annual:
        raise RuntimeError("BLS CPI annual averages were empty")
    return annual
