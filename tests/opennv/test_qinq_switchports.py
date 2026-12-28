"""Typed Ethernet QinQ switchport profile coverage."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

BASE = Path(__file__).parents[2] / "fixtures"


def research(platform, case_id):
    rows = json.loads((BASE / f"research/{platform}.json").read_text())
    return next(row for row in rows if row["id"] == case_id)["native"]


@pytest.mark.parametrize(
    "platform,case_id",
    [
        ("eos", "eos-qinq-tunnel-port"),
        ("nxos", "nxos-qinq-dot1q-tunnel"),
        ("nxos", "nxos-qinq-vlan-mapping"),
    ],
)
def test_research_qinq_cases_are_typed_and_round_trip(platform, case_id):
    native = research(platform, case_id)
    candidate = parse(platform, native)
    rendered = translate(platform, candidate)
    assert parse(platform, rendered) == candidate
    checked = check_device(platform, native, readback=rendered)
    assert not checked.passed_offline_checks
    assert checked.comparison in {"identical", "equivalent-model"}
    assert bool(checked.candidate.unresolved) == (platform == "nxos")
    assert "qinq-port-roles-tpid-and-frame-size-review-required" in checked.readback.issues


def test_eos_tunnel_accepts_explicit_switchport_and_eos_extensions():
    native = (
        "vlan 200\ninterface Ethernet30\n switchport\n"
        " switchport mode dot1q-tunnel\n switchport access vlan 200\n"
        " switchport dot1q priority tag transmit\n"
        " switchport dot1q ethertype 0x9100"
    )
    candidate = parse("eos", native)
    cfg = candidate[ROOT]["interfaces"]["interface"][0]["config"]
    assert cfg["routed"] is False
    assert cfg["mode"] == "dot1q-tunnel"
    assert cfg["eos-priority-tag-transmit"] is True
    assert cfg["eos-dot1q-ethertype"] == "0x9100"
    assert parse("eos", translate("eos", candidate)) == candidate


def test_nxos_vlan_mapping_is_unique_and_requires_trunk_mode():
    with pytest.raises(ConfigError):
        parse(
            "nxos",
            "interface Ethernet1/35\n switchport mode trunk\n"
            " switchport vlan mapping 120 dot1q-tunnel 200\n"
            " switchport vlan mapping 120 dot1q-tunnel 201",
        )
    with pytest.raises(ConfigError):
        parse(
            "nxos",
            "interface Ethernet1/35\n switchport mode access\n switchport vlan mapping 120 dot1q-tunnel 200",
        )


@pytest.mark.parametrize(
    "native",
    [
        "interface Ethernet1/35\n no switchport\n switchport mode dot1q-tunnel",
        "interface Ethernet1/35\n switchport mode dot1q-tunnel\n ip address 192.0.2.1/24",
        "interface Ethernet1/35\n switchport mode dot1q-tunnel\n switchport trunk allowed vlan 200",
        "interface Ethernet1/35\n switchport mode dot1q-tunnel\n switchport trunk native vlan 200",
        "interface Ethernet1/35\n no switchport\n switchport mode trunk\n switchport vlan mapping 120 dot1q-tunnel 200",
    ],
)
def test_qinq_rejects_routed_and_incompatible_switchport_combinations(native):
    with pytest.raises(ConfigError):
        parse("nxos", native)


@pytest.mark.parametrize(
    "mappings",
    [
        "switchport vlan mapping 120-110 dot1q-tunnel 200",
        "switchport vlan mapping 120-120 dot1q-tunnel 200",
        "switchport vlan mapping 120-130 dot1q-tunnel 200\n switchport vlan mapping 130-140 dot1q-tunnel 201",
        "switchport vlan mapping 120-130 dot1q-tunnel 200\n switchport vlan mapping 120-140 dot1q-tunnel 201",
    ],
)
def test_nxos_selective_mapping_rejects_malformed_or_overlapping_ranges(mappings):
    with pytest.raises(ConfigError):
        parse("nxos", "interface Ethernet1/35\n switchport mode trunk\n " + mappings)


def test_nxos_multi_provider_ranges_render_and_obey_provider_allowlist():
    native = (
        "interface Ethernet1/35\n switchport mode trunk\n"
        " switchport trunk allowed vlan 200-201\n"
        " switchport vlan mapping 120-129 dot1q-tunnel 200\n"
        " switchport vlan mapping 140-149 dot1q-tunnel 201"
    )
    candidate = parse("nxos", native)
    rendered = translate("nxos", candidate)
    assert "switchport vlan mapping 120-129 dot1q-tunnel 200" in rendered
    assert "switchport vlan mapping 140-149 dot1q-tunnel 201" in rendered
    assert parse("nxos", rendered) == candidate
    with pytest.raises(ConfigError):
        parse(
            "nxos",
            native.replace(
                "switchport trunk allowed vlan 200-201", "switchport trunk allowed vlan 200"
            ),
        )
    with pytest.raises(ConfigError):
        parse(
            "nxos",
            native.replace(
                "switchport trunk allowed vlan 200-201\n", "switchport access vlan 120\n"
            ),
        )


@pytest.mark.parametrize(
    "native_vlan,mapping",
    [("120", "120-129 dot1q-tunnel 200"), ("200", "120-129 dot1q-tunnel 200")],
)
def test_nxos_selective_mapping_rejects_native_vlan_overlap(native_vlan, mapping):
    with pytest.raises(ConfigError):
        parse(
            "nxos",
            "interface Ethernet1/35\n switchport mode trunk\n"
            f" switchport trunk native vlan {native_vlan}\n"
            " switchport trunk allowed vlan 120-129,200\n"
            f" switchport vlan mapping {mapping}",
        )


def test_dot1q_tunnel_mode_is_guarded_to_documented_switch_profiles():
    candidate = parse("ios", "interface Ethernet1\n switchport mode dot1q-tunnel")
    with pytest.raises(ConfigError):
        translate("sonic", candidate)
