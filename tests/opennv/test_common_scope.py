"""The working list drives the short report and the offline replay."""

import csv

import pytest

from tools.common_scope import INVENTORY, areas, report, select_rows
from tools.replay_snippets import ROOT, main, select


def test_common_roadmap_is_current_and_distinguishes_unconfirmed_support():
    data = (INVENTORY / "gaps.csv").read_text()
    roadmap = report(data)
    assert roadmap == (INVENTORY / "common.md").read_text()
    assert "Confirm platform and release support before spending lab time" not in roadmap
    assert roadmap.count("Files persisted, services absent") == 4
    assert "Tested syntax rejected" in roadmap
    assert "enrolled-edge template" in roadmap
    scope = areas()
    assert {
        "VXLAN",
        "EVPN",
        "RIP and RIPng",
        "Neighbors",
        "SNMP",
        "Syslog",
        "NAT44",
        "VLAN database",
        "Administrative state",
    } <= scope.keys()
    assert "Storage Ethernet" not in scope
    assert "../docs/nat44.md#translate-a-whole-partner-subnet" in roadmap
    assert "../docs/interface-logging.md" in roadmap
    rows = select_rows(list(csv.DictReader(data.splitlines())), scope)
    assert any(row["lab_plan"] == "?" for row in rows)
    assert all(row["lab_plan"] not in ("-", "N") for row in rows)


def test_common_scope_handles_platform_gaps_and_reuses_saved_examples():
    cases = select(ROOT, [], [], ["ios", "nxos"], common=True)
    assert {c["platform"] for c in cases} == {"ios", "nxos"}
    assert {"ios-port-events-quiet", "nxos-vxlan-nve"} <= {c["id"] for c in cases}
    assert not any("fcoe" in c["id"] for c in cases)
    assert "ios-nat44-partner-subnet" in {c["id"] for c in cases}
    alerts = select(ROOT, [], [], ["iosxr"], common=True)
    assert {"iosxr-snmp-link-override", "iosxr-snmp-link-directions"} <= {c["id"] for c in alerts}
    with pytest.raises(ValueError):
        select(ROOT, ["unsupported-feature"], [], ["ios"])
    with pytest.raises(SystemExit):
        main(["--common", "--all"])


def test_common_scope_rejects_stale_or_duplicate_features(tmp_path):
    with pytest.raises(ValueError, match="Unknown common"):
        select_rows([], {"Misspelled": "group"})
    path = tmp_path / "scope.psv"
    path.write_text("area|feature\nSwitching|STP\nSwitching|STP\n")
    with pytest.raises(ValueError, match="duplicate"):
        areas(path)
