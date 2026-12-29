"""Checks for the source checkout hardware field register exporter."""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from tools import field_checks

ROOT = Path(__file__).resolve().parents[2]


def _fixture_tree(tmp_path: Path, *, native: str = "set interfaces ethernet eth0 speed 1000"):
    inventory = tmp_path / "inventory"
    fixtures = tmp_path / "fixtures"
    hardware = fixtures / "hardware"
    inventory.mkdir()
    hardware.mkdir(parents=True)
    digest = hashlib.sha256(native.encode()).hexdigest()
    (inventory / "case-review.csv").write_text(
        "platform,domain,feature,lab_plan,collection,id,fixture,native_sha256,round_trip,offline_pass,special_handling,review_codes,missing_references,source\n"
        f"vyos,Interfaces,Port speed,H,hardware,case-1,fixtures/hardware/vyos.json,{digest},no,no,,review-me,,https://example.test/doc\n",
        encoding="utf-8",
    )
    fixture = {
        "id": "case-1",
        "feature": "Port speed",
        "source": "https://example.test/doc",
        "assumption": "NIC support depends on the device.",
        "native": native,
        "scope": "VyOS on a physical NIC.",
        "verification": "Check operational speed and duplex.",
    }
    path = hardware / "vyos.json"
    path.write_text(json.dumps([fixture]), encoding="utf-8")
    return inventory, fixtures, path, fixture


def test_build_joins_hash_verified_metadata_and_leaves_test_fields_blank(tmp_path):
    inventory, fixtures, _, _ = _fixture_tree(tmp_path)
    rows = field_checks.build_rows(inventory=inventory, fixtures=fixtures)
    assert len(rows) == 1
    row = rows[0]
    assert row["id"] == "case-1"
    assert row["fixture"] == "fixtures/hardware/vyos.json"
    assert (
        row["native_sha256"]
        == hashlib.sha256(b"set interfaces ethernet eth0 speed 1000").hexdigest()
    )
    assert row["assumption"] == "NIC support depends on the device."
    assert row["verification"] == "Check operational speed and duplex."
    assert row["scope"] == "VyOS on a physical NIC."
    assert row["lab_plan"] == "H"
    assert row["round_trip"] == "no"
    assert row["review_codes"] == "review-me"
    assert all(row[name] == "" for name in field_checks.BLANK_FIELDS)
    assert "native" not in row and "set interfaces" not in " ".join(row.values())


def test_export_writes_csv_and_refuses_to_overwrite(tmp_path):
    inventory, fixtures, _, _ = _fixture_tree(tmp_path)
    target = tmp_path / "register.csv"
    count = field_checks.export(target, inventory=inventory, fixtures=fixtures)
    assert count == 1
    with target.open(encoding="utf-8", newline="") as stream:
        row = next(csv.DictReader(stream))
    assert row["result"] == row["sanitized_evidence_ref"] == ""
    with pytest.raises(FileExistsError):
        field_checks.export(target, inventory=inventory, fixtures=fixtures)


@pytest.mark.parametrize("broken", ["stale_hash", "missing_id", "duplicate_id"])
def test_fixture_integrity_failures_are_rejected(tmp_path, broken):
    inventory, fixtures, path, fixture = _fixture_tree(tmp_path)
    if broken == "stale_hash":
        fixture["native"] = "set interfaces ethernet eth0 speed 10000"
        path.write_text(json.dumps([fixture]), encoding="utf-8")
        message = "Stale native input hash"
    elif broken == "missing_id":
        fixture["id"] = "other"
        path.write_text(json.dumps([fixture]), encoding="utf-8")
        message = "Missing hardware fixture id"
    else:
        path.write_text(json.dumps([fixture, fixture]), encoding="utf-8")
        message = "Duplicate fixture id"
    with pytest.raises(ValueError, match=message):
        field_checks.build_rows(inventory=inventory, fixtures=fixtures)


def test_empty_and_unknown_filters_are_rejected(tmp_path):
    inventory, fixtures, _, _ = _fixture_tree(tmp_path)
    with pytest.raises(ValueError, match="Unknown platform"):
        field_checks.build_rows(inventory=inventory, fixtures=fixtures, platforms=["ios"])
    with pytest.raises(ValueError, match="Unknown feature"):
        field_checks.build_rows(inventory=inventory, fixtures=fixtures, features=["NTP"])
    case_path = inventory / "case-review.csv"
    case_path.write_text(
        case_path.read_text(encoding="utf-8").replace(",hardware,", ",typed,"), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="Selection is empty"):
        field_checks.build_rows(inventory=inventory, fixtures=fixtures)


def test_spreadsheet_injection_is_rejected(tmp_path):
    inventory, fixtures, path, fixture = _fixture_tree(tmp_path)
    fixture["assumption"] = ' =HYPERLINK("https://example.test")'
    path.write_text(json.dumps([fixture]), encoding="utf-8")
    with pytest.raises(ValueError, match="Spreadsheet formula"):
        field_checks.build_rows(inventory=inventory, fixtures=fixtures)


def test_cli_supports_exact_platform_and_feature_filters(tmp_path):
    target = tmp_path / "register.csv"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.field_checks",
            str(target),
            "--platform",
            "ios",
            "--feature",
            "PTP and SyncE",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "Wrote 1 blank hardware test rows" in result.stdout
    with target.open(encoding="utf-8", newline="") as stream:
        row = next(csv.DictReader(stream))
    assert row["id"] == "ios-ie4000-peer-clock"


@pytest.mark.parametrize(
    "field,value",
    [("source", "https://example.test/stale"), ("scope", None), ("verification", " ")],
)
def test_register_rejects_incomplete_or_stale_instructions(tmp_path, field, value):
    inventory, fixtures, path, fixture = _fixture_tree(tmp_path)
    fixture[field] = value
    path.write_text(json.dumps([fixture]))
    with pytest.raises(ValueError):
        field_checks.build_rows(inventory=inventory, fixtures=fixtures)
