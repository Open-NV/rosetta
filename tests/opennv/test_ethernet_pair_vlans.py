"""An equal line rate must not hide a conflicting switchport policy."""

import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

from opennv_rosetta.cli import main
from opennv_rosetta.ethernet_pair import check_ethernet_pair

BASE = Path(__file__).resolve().parents[2]
CAPTURE = BASE / "fixtures/captures/sonic/campaigns/sonic-oc-vlan-8/sonic-oc-vlan-xe-mixed.json"
TRUNK = """interface Ethernet6
 speed 100full
 switchport
 switchport mode trunk
 switchport trunk native vlan 222
 switchport trunk allowed vlan 220-222
!
"""
ACCESS = """interface Ethernet2
 speed 100full
 switchport
 switchport mode access
 switchport access vlan 220
!
"""


def sonic():
    data = json.loads(CAPTURE.read_text())["sanitized_readback_config"]
    # These speeds are synthetic. The original guest returned only VLAN data.
    data["PORT"] = {p: {"speed": "100"} for p in ("Ethernet4", "Ethernet8")}
    return data


def compare(a, b):
    return check_ethernet_pair("eos", a, "eos", b)


def test_rate_match_is_insufficient_when_the_native_vlan_changes():
    result = compare(TRUNK, TRUNK.replace("native vlan 222", "native vlan 221"))
    assert not result.passed_pair_checks
    assert result.issues == ("native-vlan-mismatch",)
    assert {"speed-mbps", "native-vlan", "trunk-allowed", "switchport-mode"} <= set(result.compared)


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        (TRUNK, ACCESS, {"switchport-mode-mismatch"}),
        (TRUNK, TRUNK.replace("220-222", "220,222"), {"trunk-vlans-left-only"}),
        (TRUNK, TRUNK.replace("220-222", "220-223"), {"trunk-vlans-right-only"}),
        (
            TRUNK,
            TRUNK.replace("220-222", "221-223"),
            {"trunk-vlans-left-only", "trunk-vlans-right-only"},
        ),
        (
            TRUNK,
            "interface Ethernet3\n speed 100full\n no switchport\n",
            {"routed-switchport-mismatch"},
        ),
        (ACCESS, ACCESS.replace("vlan 220", "vlan 221"), {"access-vlan-mismatch"}),
    ],
)
def test_equal_speed_does_not_hide_changed_settings(first, second, expected):
    result = compare(first, second)
    assert not result.passed_pair_checks and set(result.issues) == expected
    assert "speed-mbps" in result.compared


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (
            TRUNK.replace(" switchport trunk native vlan 222\n", ""),
            "native-vlan-not-explicit-on-both",
        ),
        (
            TRUNK.replace(" switchport trunk allowed vlan 220-222\n", ""),
            "trunk-allowed-not-explicit-on-both",
        ),
        (TRUNK.replace("220-222", "none"), "empty-trunk-vlan-set"),
        (TRUNK.replace("220-222", "220-221"), "native-vlan-excluded-from-trunk"),
        (ACCESS.replace(" switchport access vlan 220\n", ""), "access-vlan-not-explicit-on-both"),
        (ACCESS.replace(" switchport mode access\n", ""), "switchport-mode-not-explicit-on-both"),
    ],
)
def test_incomplete_or_excluded_vlan_needs_review_even_on_symmetric_links(change, expected):
    result = compare(change, change)
    assert not result.passed_pair_checks and expected in result.reviews


def test_explicit_list_normalization_and_absent_policy():
    assert compare(TRUNK, TRUNK.replace("220-222", "222,220,221")).passed_pair_checks
    assert compare(ACCESS, ACCESS).passed_pair_checks
    result = compare(ACCESS, "interface Ethernet1\n speed 100full\n")
    assert (
        not result.passed_pair_checks and "switchport-mode-not-explicit-on-both" in result.reviews
    )


@pytest.mark.parametrize(
    ("native", "port", "field"),
    [(ACCESS, "Ethernet4", "access-vlan"), (TRUNK, "Ethernet8", "native-vlan")],
)
def test_sonic_membership_and_cli_compare_without_exposing_port_or_vlan(native, port, field):
    for include_rate in (False, True):
        data = sonic()
        if not include_rate:
            del data["PORT"]
        result = check_ethernet_pair("sonic", json.dumps(data), "eos", native, left_port=port)
        assert result.passed_pair_checks is include_rate
        assert field in result.compared and not result.issues
        assert "vlan-forwarding-unverified" in result.reviews
        assert all(
            x not in json.dumps(asdict(result)) for x in ("Ethernet", "220", "221", "222", "LAB_")
        )


@pytest.mark.parametrize(
    ("mutation", "expected"),
    [
        ("missing", "sonic-vlan-declaration-missing"),
        ("down", "sonic-vlan-administratively-disabled"),
        ("priority", "priority-tagging-review-required"),
    ],
)
def test_sonic_declaration_and_priority_guards(mutation, expected):
    data = sonic()
    if mutation == "missing":
        del data["VLAN"]["Vlan220"]
    elif mutation == "down":
        data["VLAN"]["Vlan220"]["admin_status"] = "down"
    else:
        data["VLAN_MEMBER"]["Vlan220|Ethernet4"]["tagging_mode"] = "priority_tagged"
    result = check_ethernet_pair("eos", ACCESS, "sonic", json.dumps(data), right_port="Ethernet4")
    assert not result.passed_pair_checks
    assert expected in result.reviews


def test_all_tagged_is_distinct_from_cli_native():
    data = sonic()
    data["VLAN_MEMBER"]["Vlan222|Ethernet8"]["tagging_mode"] = "tagged"
    result = check_ethernet_pair("eos", TRUNK, "sonic", json.dumps(data), right_port="Ethernet8")
    assert not result.passed_pair_checks and "native-vlan-mismatch" in result.issues
    text = json.dumps(data)
    result = check_ethernet_pair(
        "sonic", text, "sonic", text, left_port="Ethernet8", right_port="Ethernet8"
    )
    assert result.passed_pair_checks


def test_cli_stops_before_using_mismatched_trunk(tmp_path, monkeypatch, capsys):
    left = tmp_path / "left.cfg"
    right = tmp_path / "right.cfg"
    left.write_text(TRUNK)
    right.write_text(TRUNK.replace("native vlan 222", "native vlan 221"))
    monkeypatch.setattr(
        sys, "argv", ["rosetta", "check-ethernet-pair", "eos", str(left), "eos", str(right)]
    )
    with pytest.raises(SystemExit) as exc:
        main()
    report = json.loads(capsys.readouterr().out)
    assert exc.value.code == 1 and report["issues"] == ["native-vlan-mismatch"]
