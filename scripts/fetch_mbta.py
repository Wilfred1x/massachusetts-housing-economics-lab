"""Fetch official MBTA Communities Section 3A classifications.

Mass.gov blocked direct downloads from this environment (HTTP 403). The
pipeline therefore retrieves the same official EOHLC documents from the
Internet Archive copies of the Mass.gov URLs and records both the original
Mass.gov URL and the archive URL.
"""

from __future__ import annotations

import re
import subprocess

import pandas as pd

from scripts.config import RAW_DIR
from scripts.utils import download, normalize_muni_name

CATEGORY_PDF_URL = (
    "https://www.mass.gov/doc/section-3a-regulations-community-categories-and-reqs/download"
)
CATEGORY_PDF_ARCHIVE = (
    "https://web.archive.org/web/20250907020413/"
    "https://www.mass.gov/doc/section-3a-regulations-community-categories-and-reqs/download"
)
COMPLIANCE_CSV_URL = (
    "https://www.mass.gov/files/csv/2026-03/Compliance%20Status%20Sheet%20as%20of%203-20-26.csv"
)
COMPLIANCE_CSV_ARCHIVE = (
    "https://web.archive.org/web/20260321220405/"
    "https://www.mass.gov/files/csv/2026-03/Compliance%20Status%20Sheet%20as%20of%203-20-26.csv"
)
CATEGORY_DEADLINES = {
    "Rapid Transit": "2023-12-31",
    "Commuter Rail": "2024-12-31",
    "Adjacent Community": "2024-12-31",
    "Adjacent Small Town": "2025-12-31",
}
NAME_ALIASES = {
    "manchester": "manchesterbythesea",
}


def fetch_mbta_classifications() -> pd.DataFrame:
    pdf_path = RAW_DIR / "mbta_community_categories_20250114.pdf"
    csv_path = RAW_DIR / "mbta_compliance_status_2026-03-20.csv"
    download(CATEGORY_PDF_ARCHIVE, pdf_path)
    download(COMPLIANCE_CSV_ARCHIVE, csv_path)
    text = subprocess.check_output(["pdftotext", "-layout", str(pdf_path), "-"], text=True)
    rows = []
    pattern = re.compile(
        r"^(?P<name>[A-Za-z .'-]+?)\s+"
        r"(?P<category>Rapid Transit|Commuter Rail|Adjacent Community|Adjacent Small Town)\s+"
    )
    for line in text.splitlines():
        match = pattern.match(line.strip())
        if not match:
            continue
        name = match.group("name").strip()
        category = match.group("category")
        rows.append(
            {
                "mbta_name": name,
                "name_norm": NAME_ALIASES.get(normalize_muni_name(name), normalize_muni_name(name)),
                "mbta_category": category,
                "compliance_deadline": CATEGORY_DEADLINES[category],
                "section_3a_community": True,
            }
        )
    frame = pd.DataFrame(rows).drop_duplicates("name_norm")
    compliance = pd.read_csv(csv_path)
    compliance["name_norm"] = compliance["Municipality"].map(
        lambda value: NAME_ALIASES.get(normalize_muni_name(str(value)), normalize_muni_name(str(value)))
    )
    compliance["compliance_status"] = compliance["Compliance Status"].astype(str).str.strip()
    frame = frame.merge(
        compliance[["name_norm", "compliance_status", "Compliance Deadlines"]],
        on="name_norm",
        how="left",
    )
    frame.attrs["source"] = {
        "category_pdf_mass_gov": CATEGORY_PDF_URL,
        "category_pdf_archive": CATEGORY_PDF_ARCHIVE,
        "compliance_csv_mass_gov": COMPLIANCE_CSV_URL,
        "compliance_csv_archive": COMPLIANCE_CSV_ARCHIVE,
        "document_date": "2025-01-14",
        "retrieval_date": "2026-12-26",
        "n_communities": int(len(frame)),
    }
    return frame


def attach_mbta(municipalities: pd.DataFrame, mbta: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    work = municipalities.copy()
    drop = [c for c in ["mbta_name", "mbta_category", "compliance_deadline", "section_3a_community", "compliance_status", "Compliance Deadlines"] if c in work.columns]
    work = work.drop(columns=drop)
    work["name_norm"] = work["name"].map(normalize_muni_name)
    merged = work.merge(mbta, on="name_norm", how="left")
    merged["section_3a_community"] = merged["section_3a_community"].eq(True)
    merged["mbta_category"] = merged["mbta_category"].fillna("Not a Section 3A community")
    unmatched = sorted(set(mbta["name_norm"]) - set(work["name_norm"]))
    report = {
        "n_section_3a": int(merged["section_3a_community"].sum()),
        "n_not_section_3a": int((~merged["section_3a_community"]).sum()),
        "boston_exempt_note": (
            "Boston is served by the MBTA but is exempt from the Zoning Act, including Section 3A. "
            "Boston is therefore not in the official 177-community table and is included in the "
            "174 municipalities that are not Section 3A communities."
        ),
        "unmatched_official_names": unmatched,
        "category_counts": merged.loc[merged["section_3a_community"], "mbta_category"].value_counts().to_dict(),
        "source": mbta.attrs.get("source", {}),
    }
    return merged.drop(columns=["name_norm"]), report
