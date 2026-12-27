"""Load verified processed outputs. Publication text must not invent statistics."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"

DISCLOSURE = (
    "AI-assisted tools were used during project development, including programming, "
    "debugging, statistical implementation, cross-checking numerical results, and "
    "document preparation."
)

LIVE_APP = "https://wilfred1x.github.io/massachusetts-housing-economics-lab/"
REPO = "https://github.com/Wilfred1x/massachusetts-housing-economics-lab"
RELEASE = "https://github.com/Wilfred1x/massachusetts-housing-economics-lab/releases/tag/v7.0.2"
BRIEF_PDF = f"{LIVE_APP}downloads/executive_research_brief.pdf"
PAPER_PDF = f"{LIVE_APP}downloads/main_working_paper.pdf"
APPENDIX_PDF = f"{LIVE_APP}downloads/technical_appendix.pdf"


def load_bundle() -> dict:
    analysis = json.loads((PROCESSED / "analysis_results.json").read_text(encoding="utf-8"))
    quality = json.loads((PROCESSED / "data_quality_report.json").read_text(encoding="utf-8"))
    simulator = json.loads((PROCESSED / "simulator_validation.json").read_text(encoding="utf-8"))
    audit = json.loads((PROCESSED / "missing_rent_audit.json").read_text(encoding="utf-8"))
    dictionary = json.loads((PROCESSED / "data_dictionary.json").read_text(encoding="utf-8"))
    robustness = json.loads((PROCESSED / "robustness_suite.json").read_text(encoding="utf-8"))
    spatial = json.loads((PROCESSED / "spatial_results.json").read_text(encoding="utf-8"))
    econometric = json.loads((PROCESSED / "econometric_results.json").read_text(encoding="utf-8"))
    mbta = json.loads((PROCESSED / "mbta_policy_study.json").read_text(encoding="utf-8"))
    mbta_classes = json.loads((PROCESSED / "mbta_communities.json").read_text(encoding="utf-8"))
    measurement = json.loads((PROCESSED / "measurement_error_analysis.json").read_text(encoding="utf-8"))
    latest = pd.read_csv(PROCESSED / "municipalities_acs2024.csv")
    earlier = pd.read_csv(PROCESSED / "municipalities_acs2019.csv")
    return {
        "analysis": analysis,
        "quality": quality,
        "simulator": simulator,
        "audit": audit,
        "dictionary": dictionary,
        "robustness": robustness,
        "spatial": spatial,
        "econometric": econometric,
        "mbta": mbta,
        "mbta_classes": mbta_classes,
        "measurement": measurement,
        "latest": latest,
        "earlier": earlier,
    }


def money(value: float | int | None, digits: int = 0) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "missing"
    return f"${value:,.{digits}f}"


def num(value: float | int | None, digits: int = 3) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "missing"
    return f"{value:,.{digits}f}"


def pct(value: float | None, digits: int = 1) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "missing"
    return f"{value * 100:.{digits}f}%"


def pval(value: float | None) -> str:
    if value is None:
        return "missing"
    if value < 0.001:
        return "<0.001"
    return f"{value:.3f}"


def coef_row(model: dict, term: str) -> dict:
    for row in model["coefficients"]:
        if row["term"] == term:
            return row
    raise KeyError(term)
