"""Check the public quick start and keep unsupported items out of the OS tables."""

import re
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, parse, translate
from opennv_rosetta.audit import audit
from tools.readme_features import END, NAMES, START, readme_tables

ROOT = Path(__file__).resolve().parents[2]


def test_readme_examples_match_output():
    text = (ROOT / "README.md").read_text()
    assert ".venv/bin/rosetta audit eos examples/leaf.cfg" in text
    report = audit("eos", (ROOT / "examples/leaf.cfg").read_text())
    assert report.accepted and report.accepted_stanzas == report.stanza_count == 3
    source = re.search(r'config = """(.*?)"""', text, re.S)[1]
    expected = re.search(r"```text\n(.*?)```", text, re.S)[1]
    assert translate("iosxr", parse("iosxe", source)).strip() == expected.strip()


def test_os_tables_keep_only_supported_examples_and_preserve_prose():
    inventory = """platform,domain,feature,primary_case,lab_plan
iosxe,Routing,RIP and RIPng,typed fragment,V
iosxe,Security,MACsec,typed fragment,H
iosxe,Services,Unverified,missing,?
iosxe,Routing,Text only,native example,P
iosxe,Services,Limited,typed fragment,N
iosxe,Services,Excluded,typed fragment,-
"""
    template = f"Introduction\n{START}\nOld tables\n{END}\nMore information"
    page = readme_tables(template, inventory)
    assert set(NAMES) == set(PLATFORMS)
    assert page.count("<details>") == page.count("</details>") == len(PLATFORMS)
    assert page.startswith("Introduction\n") and page.endswith("\nMore information")
    assert "RIP and RIPng" in page and "MACsec" in page
    assert all(
        v not in page for v in ("Old tables", "Unverified", "Text only", "Limited", "Excluded")
    )
    assert readme_tables(page, inventory) == page
    with pytest.raises(ValueError):
        readme_tables(template.replace(END, ""), inventory)
