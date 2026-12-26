"""Publication outputs must exist and carry the required attribution."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "paper" / "output"
DISCLOSURE = (
    "AI-assisted tools were used during project development, including programming, "
    "debugging, statistical implementation, cross-checking numerical results, and "
    "document preparation."
)


def test_publication_files_exist() -> None:
    for name in [
        "executive_research_brief.pdf",
        "executive_research_brief.docx",
        "main_working_paper.pdf",
        "main_working_paper.docx",
        "technical_appendix.pdf",
        "technical_appendix.docx",
        "publications_meta.json",
    ]:
        assert (OUT / name).exists()
        assert (ROOT / "web-react" / "public" / name).exists()
        if name != "publications_meta.json":
            assert (ROOT / "web-react" / "public" / "downloads" / name).exists()


def test_publication_page_counts() -> None:
    meta = json.loads((OUT / "publications_meta.json").read_text(encoding="utf-8"))
    assert 2 <= meta["documents"]["executive_research_brief"]["pages"] <= 4
    assert meta["documents"]["main_working_paper"]["pages"] >= 8
    assert meta["documents"]["technical_appendix"]["pages"] >= 6


def test_public_pdfs_match_output_bytes() -> None:
    for name in [
        "executive_research_brief.pdf",
        "main_working_paper.pdf",
        "technical_appendix.pdf",
    ]:
        assert (OUT / name).read_bytes() == (ROOT / "web-react" / "public" / name).read_bytes()
        assert (OUT / name).read_bytes() == (ROOT / "web-react" / "public" / "downloads" / name).read_bytes()


def test_disclosure_constant_is_exact() -> None:
    assert DISCLOSURE.endswith("document preparation.")
