"""Relative evidence links must resolve in a checkout with no private lab cache."""

import re
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]


def test_project_markdown_has_local_evidence_and_no_placeholder_links():
    pages = [ROOT / "README.md"]
    for folder in ("docs", "inventory", "fixtures", "lab"):
        pages.extend((ROOT / folder).rglob("*.md"))
    missing = set()
    for page in pages:
        if page == ROOT / "docs/NTC-README.md":
            continue  # Preserved upstream documentation has a different layout.
        for raw in re.findall(r"\]\(([^)\s]+)\)", page.read_text()):
            link = unquote(raw.split("#", 1)[0])
            if not link or link.startswith(("https://", "http://", "mailto:")):
                continue
            target = (page.parent / link).resolve()
            if not target.is_relative_to(ROOT) or not target.exists():
                missing.add((str(page.relative_to(ROOT)), link))
    assert not missing
