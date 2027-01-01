"""Independent examples for NX-OS EVPN segment inheritance and peer checks."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.cli import main
from opennv_rosetta.nxos_esi import effective
from opennv_rosetta.peer_check import check_pair

ROOT_DIR = Path(__file__).parents[2]
LEAVES = [ROOT_DIR / f"examples/nxos-esi-leaf-{side}.cfg" for side in "ab"]
A, B = [path.read_text() for path in LEAVES]


def segment(command, *, mac="0200.0000.aa01", port=10):
    header = "evpn multihoming\n"
    if mac:
        header += " system-mac " + mac + "\n"
    return (
        header + f"interface port-channel{port}\n switchport\n ethernet-segment\n  esi {command}\n"
    )


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("0001.0203.0405.0607.0809", "00010203040506070809"),
        ("system-mac", "0302000000aa0100000a"),
        ("system-mac 0", "0302000000aa01000000"),
        ("system-mac 16777215", "0302000000aa01ffffff"),
        ("system-mac 0200.0000.bb02", "0302000000bb0200000a"),
        ("system-mac 0200.0000.bb02 257", "0302000000bb02000101"),
    ],
)
def test_all_esi_forms_resolve_without_inventing_explicit_values(command, expected):
    raw = segment(command)
    model = parse("nxos", raw)
    config = model[ROOT]["cisco-nve"]
    row = config["cisco-esi-interface"][0]
    assert effective(config, row) == expected
    assert "  esi " + command + "\n" in translate("nxos", model)
    assert parse("nxos", translate("nxos", model)) == model
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    assert "nxos-esi-core-tracking-missing" in check_device("nxos", raw).candidate.issues


@pytest.mark.parametrize(
    "bad",
    [
        "0000.0000.0000.0000.0000",
        "0101.0203.0405.0607.0809",
        "0000.0000.0000.0000",
        "0001.0203.0405.0607.08xz",
        "system-mac 16777216",
        "system-mac -1",
        "system-mac 01",
        "system-mac 0200.0000.aaa1 16777216",
        "system-mac 10 11",
        "system-mac 0200.0000.aa",
    ],
)
def test_invalid_or_reserved_esi_is_rejected(bad):
    with pytest.raises(ConfigError):
        parse("nxos", segment(bad))


@pytest.mark.parametrize(
    "line",
    [
        "df-election time 0.9",
        "df-election time 3.1",
        "df-election time 2.00",
        "ethernet-segment delay-restore time 29",
        "ethernet-segment delay-restore time 1001",
        "frr anycast source-ip 0.0.0.0",
        "frr anycast source-ip 239.1.1.1",
        "frr anycast source-ip 2001:db8::1",
        "ead-evi route extra",
        "df-election mode invalid",
        "system-mac 0200.0000.aa01\n system-mac 0200.0000.aa02",
        "ead-evi route\n ead-evi route",
    ],
)
def test_invalid_global_values_are_rejected(line):
    with pytest.raises(ConfigError):
        parse("nxos", "evpn multihoming\n " + line + "\n")


def test_local_mac_override_and_manual_type_zero_do_not_require_a_global_mac():
    for command in (
        "system-mac 0200.0000.AA01",
        "system-mac 0200.0000.aa01 12",
        "0001.0203.0405.0607.0809",
    ):
        raw = segment(command, mac=None)
        model = parse("nxos", raw)
        assert "esi-system-mac" not in model[ROOT]["cisco-nve"]
        assert parse("nxos", translate("nxos", model)) == model
    with pytest.raises(ConfigError):
        parse("nxos", segment("system-mac", mac=None))


def test_no_ambiguous_segment_in_structured_data():
    original = parse("nxos", A)
    for fields in (
        {"discriminator": 10},
        {"type-0": "0001.0203.0405.0607.0809"},
        {"use-port-number": False},
    ):
        broken = deepcopy(original)
        broken[ROOT]["cisco-nve"]["cisco-esi-interface"][0].update(fields)
        with pytest.raises(ConfigError):
            translate("nxos", broken)


@pytest.mark.parametrize(
    "bad",
    [
        A.replace("  no switchport", "  switchport", 1),
        A.replace(
            "  switchport\n  switchport mode trunk\n  switchport trunk allowed vlan 110,120",
            "  no switchport",
            1,
        ),
        A.replace("    esi 0001.0203.0405.0607.0809", "    esi system-mac 10"),
        A.replace("    esi 0001.0203.0405.0607.0809", "    esi system-mac 0200.0000.AA01 10"),
        A.replace(
            "  evpn multihoming core-tracking",
            "  evpn multihoming core-tracking\n  evpn multihoming core-tracking",
            1,
        ),
        A + "vpc domain 11\n",
        A.replace("interface Ethernet1/1", "interface Vlan110"),
        A.replace(
            "  ethernet-segment\n    esi system-mac",
            "  ethernet-segment\n    esi system-mac\n    esi system-mac 11",
        ),
    ],
)
def test_local_role_conflicts_and_duplicate_effective_identifiers_are_rejected(bad):
    with pytest.raises(ConfigError):
        parse("nxos", bad)


def test_peer_check_compares_resolved_identifiers_not_port_numbers():
    for left, right in ((A, B), (B, A)):
        report = check_pair("nxos", left, right)
        assert report.passed_pair_checks and not report.issues
        assert "nxos-esi-peer-platform-and-failover-review-required" in report.reviews
    local = B.replace("    esi system-mac 10", "    esi system-mac 0200.0000.aa01 10").replace(
        "  system-mac 0200.0000.aa01\n", ""
    )
    assert check_pair("nxos", A, local).passed_pair_checks
    assert check_pair(
        "nxos", A, B.replace("df-election time 1.0", "df-election time 1")
    ).passed_pair_checks


@pytest.mark.parametrize(
    ("old", "new", "issue"),
    [
        ("esi system-mac 10", "esi system-mac", "nxos-esi-identifier-mismatch"),
        ("0001.0203.0405.0607.0809", "0001.0203.0405.0607.080a", "nxos-esi-identifier-mismatch"),
        ("203.0.113.12", "203.0.113.11", "nxos-esi-frr-source-reused"),
        ("198.51.100.0/31", "192.0.2.0/31", "nxos-esi-duplicate-core-address"),
        ("  evpn multihoming core-tracking\n", "", "nxos-esi-core-tracking-missing"),
        (
            "  frr anycast source-ip 203.0.113.12\n",
            "",
            "nxos-esi-check-pip-mode-fast-reroute-source",
        ),
        ("df-election time 1.0", "df-election time 2.0", "nxos-esi-election-or-recovery-mismatch"),
        ("  df-election mode modulo\n", "", "nxos-esi-election-or-recovery-mismatch"),
        ("  ead-evi route\n", "", "nxos-esi-election-or-recovery-mismatch"),
        (
            "delay-restore time 180",
            "delay-restore time 190",
            "nxos-esi-election-or-recovery-mismatch",
        ),
        ("110,120", "110", "nxos-esi-service-mismatch"),
        ("110,120", "110,121", "nxos-esi-service-vlans-incomplete"),
        (
            "channel-group 20 mode active",
            "channel-group 20 mode passive",
            "insufficient-active-lacp-members",
        ),
        ("feature lacp\n", "", "missing-lacp-feature"),
    ],
)
def test_peer_disagreement_reports_no_identifiers(old, new, issue):
    assert old in B
    result = check_pair("nxos", A, B.replace(old, new))
    assert not result.passed_pair_checks and issue in result.issues
    assert "203.0.113." not in repr(result) and "0200." not in repr(result)


def test_peer_cli_can_compare_the_two_reviewed_leaves(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["rosetta", "check-pair", "nxos", *map(str, LEAVES)])
    main()
    assert json.loads(capsys.readouterr().out)["passed_pair_checks"]
    vpc = next(
        row["native"]
        for row in json.loads((ROOT_DIR / "fixtures/hardware/nxos.json").read_bytes())
        if row["id"].startswith("nxos-ethernet-pair-")
    )
    assert "nxos-esi-vpc-peer-mismatch" in check_pair("nxos", A, vpc).issues


def test_same_vlan_numbers_can_hide_different_overlay_networks():
    def mapped(text):
        return (
            ("feature vn-segment-vlan-based\n" + text)
            .replace("  name USERS-A", "  name USERS-A\n  vn-segment 50110")
            .replace("  name USERS-B", "  name USERS-B\n  vn-segment 50120")
        )

    left, right = mapped(A), mapped(B)
    assert check_pair("nxos", left, right).passed_pair_checks
    other = right.replace("vn-segment 50120", "vn-segment 50220")
    assert "nxos-esi-service-mismatch" in check_pair("nxos", left, other).issues
    partial = right.replace("  vn-segment 50120\n", "")
    assert "nxos-esi-vni-bindings-incomplete" in check_pair("nxos", left, partial).issues


@pytest.mark.parametrize("alias", ["ethernet 1/1", "Ethernet 1/1", "Ethernet1/1/1", "ethernet1/1"])
def test_core_link_spelling_keeps_one_routed_interface(alias):
    text = A.replace("interface Ethernet1/1\n", "interface " + alias + "\n")
    model = parse("nxos", text)
    rendered = translate("nxos", model)
    assert rendered.count("evpn multihoming core-tracking") == 2
    assert len(model[ROOT]["interfaces"]["interface"]) == 6
    assert parse("nxos", rendered) == model
    assert check_pair("nxos", text, B).passed_pair_checks
