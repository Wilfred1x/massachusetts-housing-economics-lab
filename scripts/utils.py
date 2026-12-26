"""Shared helpers for downloading, parsing, and missing-value handling."""

from __future__ import annotations

import math
import re
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests

from scripts.config import ACS_JAM_VALUES, RAW_DIR, USER_AGENT

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": USER_AGENT})


def ensure_dirs() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)


def download(url: str, dest: Path, timeout: int = 180, retries: int = 4) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            with SESSION.get(url, timeout=timeout, stream=True) as response:
                response.raise_for_status()
                tmp = dest.with_suffix(dest.suffix + ".part")
                with tmp.open("wb") as handle:
                    for chunk in response.iter_content(chunk_size=1 << 16):
                        if chunk:
                            handle.write(chunk)
                tmp.replace(dest)
            return dest
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            time.sleep(2**attempt)
    raise RuntimeError(f"Failed to download {url}: {last_error}")


def get_json(url: str, timeout: int = 90, retries: int = 4) -> Any:
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            response = SESSION.get(url, timeout=timeout)
            response.raise_for_status()
            return response.json()
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            time.sleep(2**attempt)
    raise RuntimeError(f"Failed to GET JSON {url}: {last_error}")


def get_text(url: str, timeout: int = 90, retries: int = 4) -> str:
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            response = SESSION.get(url, timeout=timeout)
            response.raise_for_status()
            return response.text
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            time.sleep(2**attempt)
    raise RuntimeError(f"Failed to GET text {url}: {last_error}")


def to_number(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if text == "" or text in {".", "-", "**", "***", "N", "null", "None"}:
            return None
        try:
            value = float(text)
        except ValueError:
            return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    if number in ACS_JAM_VALUES or int(number) in ACS_JAM_VALUES:
        return None
    return number


def safe_div(numer: float | None, denom: float | None) -> float | None:
    if numer is None or denom is None:
        return None
    if denom == 0:
        return None
    return numer / denom


def moe_cv(estimate: float | None, moe: float | None) -> float | None:
    """Coefficient of variation using the ACS 90% MOE: SE = MOE / 1.645."""
    estimate = to_number(estimate)
    moe = to_number(moe)
    if estimate is None or moe is None:
        return None
    if estimate == 0:
        return None
    se = moe / 1.645
    return abs(se / estimate)


def census_reliability_class(estimate: float | None, moe: float | None) -> str | None:
    """Census Bureau CV classes: High <15%, Moderate 15-30%, Low >=30%."""
    estimate = to_number(estimate)
    moe = to_number(moe)
    if estimate is None:
        return "Missing"
    cv = moe_cv(estimate, moe)
    if cv is None:
        return None
    if cv < 0.15:
        return "High"
    if cv < 0.30:
        return "Moderate"
    return "Low"


def reliability_flag(estimate: float | None, moe: float | None) -> str | None:
    estimate = to_number(estimate)
    moe = to_number(moe)
    if estimate is None:
        return "missing"
    cv = moe_cv(estimate, moe)
    if cv is None:
        return None
    if cv > 0.40:
        return "unreliable_cv_gt_0_40"
    if cv > 0.30:
        return "caution_cv_gt_0_30"
    return "reliable"


def normalize_muni_name(name: str) -> str:
    text = name.lower()
    text = text.replace("massachusetts", " ")
    text = re.sub(r"\b(city|town|county|subdivision|not defined)\b", " ", text)
    text = re.sub(r"[^a-z]", "", text)
    return text


def json_ready(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (np.floating, float)):
        if math.isnan(float(value)) or math.isinf(float(value)):
            return None
        return float(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if pd.isna(value):
        return None
    return value


def records_from_frame(df: pd.DataFrame) -> list[dict[str, Any]]:
    records = []
    for row in df.to_dict(orient="records"):
        records.append({key: json_ready(val) for key, val in row.items()})
    return records
