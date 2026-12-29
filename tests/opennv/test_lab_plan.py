"""The offline plan must retain all selected evidence and negative history."""

import csv
import json
import subprocess
import sys

import pytest

from tools import lab_plan


def table(name):
    with (lab_plan.INVENTORY / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def test_every_case_and_indexed_observation_is_reachable():
    gaps = table("gaps.csv")
    report = lab_plan.build({r["feature"] for r in gaps})
    assert report["combinations"] == len(gaps) == sum(report["by_plan"].values())
    assert set(report["by_plan"]) == set(lab_plan.PLANS)
    cases = set()
    for row, gap in zip(report["rows"], gaps, strict=True):
        assert row["platform"] == gap["platform"] and row["feature"] == gap["feature"]
        assert row["plan"] == gap["lab_plan"] and row["primary_case"] == gap["primary_case"]
        assert [str(e["line"]) for e in row["evidence"]] == gap["evidence_lines"].split()
        for item in row["cases"]:
            cases.add((row["platform"], row["feature"], item["id"], item["native_sha256"]))
        for e in row["evidence"]:
            source = e["source"].split("#")[0]
            assert source.startswith("https://") or (lab_plan.INVENTORY.parent / source).exists()
    assert cases == {
        (r["platform"], r["feature"], r["id"], r["native_sha256"]) for r in table("case-review.csv")
    }


def test_ethernet_plan_separates_rip_and_crypto_platform_requirements():
    report = lab_plan.build(lab_plan.ETHERNET_WAN)
    plans = {(r["platform"], r["feature"]): r["plan"] for r in report["rows"]}
    assert len(plans) == 8 * len(lab_plan.ETHERNET_WAN)
    assert plans["iosxe", "RIP and RIPng"] == "V"
    assert plans["iosxe_sdwan", "RIP and RIPng"] == "C"
    assert plans["sonic", "RIP and RIPng"] == "?"
    assert plans["iosxe", "MACsec forwarding"] == "H"
    assert plans["vyos", "MACsec forwarding"] == "P"


def test_selection_preserves_negative_and_incomplete_history():
    result = lab_plan.build(["RADIUS", "RADIUS"], ["iosxe"])
    assert result["combinations"] == 1
    row = result["rows"][0]
    assert {"local-rejection", "local-readback", "local-incomplete"} <= {
        e["status"] for e in row["evidence"]
    }
    assert "review negative evidence" in row["open_checks"]


@pytest.mark.parametrize(
    "features,platforms", [([], None), (["RIP"], ["ios"]), (["LACP"], ["bad"])]
)
def test_misspelled_or_empty_scope_never_produces_an_empty_success(features, platforms):
    with pytest.raises(ValueError):
        lab_plan.build(features, platforms)


@pytest.mark.parametrize("index", ["gaps.csv", "case-review.csv", "virtual-evidence.psv"])
def test_stale_rows_cannot_be_attached_to_another_profile(monkeypatch, index):
    read = lab_plan._rows

    def damaged(directory, name):
        records = read(directory, name)
        if index == name:
            records = [r for r in records if r["platform"] != "iosxe"]
        return records

    monkeypatch.setattr(lab_plan, "_rows", damaged)
    with pytest.raises(ValueError):
        lab_plan.build(["RADIUS"], ["iosxe"])


def test_no_install_needed_to_generate_a_scoped_plan():
    cli = lab_plan.INVENTORY.parent / "tools/lab_plan.py"
    proc = subprocess.run(
        [
            sys.executable,
            "-I",
            str(cli),
            "--platform",
            "ios",
            "--platform",
            "iosxe",
            "--feature",
            "Ethernet WAN",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(proc.stdout) == lab_plan.build(["Ethernet WAN"], ["ios", "iosxe"])
