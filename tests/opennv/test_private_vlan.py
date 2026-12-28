from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos"])
def test_existing_cisco_research_examples_round_trip(profile):
    cases = json.loads((ROOT / "fixtures/research" / f"{profile}.json").read_text())
    rows = [row for row in cases if row.get("feature") == "private-vlan"]
    assert rows
    for row in rows:
        candidate = parse(profile, row["native"])
        result = candidate["opennv-rosetta:device"]["private-vlan"]
        assert result["profile"] == profile
        assert parse(profile, translate(profile, candidate)) == candidate


def test_eos_native_secondary_and_access_port_form_round_trips():
    native = (
        "vlan 100\n"
        "vlan 101\n"
        " private-vlan isolated primary vlan 100\n"
        "vlan 102\n"
        " private-vlan community primary vlan 100\n"
        "interface Ethernet3\n"
        " switchport access vlan 101\n"
    )
    candidate = parse("eos", native)
    private_vlan = candidate["opennv-rosetta:device"]["private-vlan"]
    assert private_vlan["pvlan-domain"] == [
        {
            "primary-vlan": 100,
            "pvlan-secondary": [
                {"vlan-id": 101, "kind": "isolated"},
                {"vlan-id": 102, "kind": "community"},
            ],
        }
    ]
    assert parse("eos", translate("eos", candidate)) == candidate


@pytest.mark.parametrize(
    "native",
    [
        "vlan 100\n private-vlan primary\nvlan 101\n private-vlan isolated\n private-vlan association 101\n",
        "vlan 100\n private-vlan primary\nvlan 101\n private-vlan isolated\ninterface Ethernet3\n switchport mode private-vlan host\n switchport private-vlan host-association 100 101\n",
        "vlan 100\n private-vlan primary\nvlan 101\n private-vlan community\ninterface Ethernet4\n switchport mode private-vlan promiscuous\n switchport private-vlan mapping 100 101\n",
    ],
)
def test_eos_rejects_cisco_pvlan_spellings(native):
    with pytest.raises(ConfigError):
        parse("eos", native)


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "vlan 100\n private-vlan primary\nvlan 101\n private-vlan isolated\n"),
        (
            "iosxe",
            "vlan 100\n private-vlan primary\nvlan 101\n private-vlan isolated\n private-vlan association 101\n",
        ),
        (
            "nxos",
            "feature private-vlan\nvlan 100\n private-vlan primary\nvlan 101\n private-vlan isolated\n private-vlan association 101\n",
        ),
    ],
)
def test_incomplete_or_wrongly_scoped_domains_are_rejected(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


def test_nxos_private_vlan_requires_feature_activation():
    native = (
        "vlan 100\n private-vlan primary\n private-vlan association 101\n"
        "vlan 101\n private-vlan isolated\n"
    )
    with pytest.raises(ConfigError):
        parse("nxos", native)


@pytest.mark.parametrize(
    "profile,native",
    [
        (
            "ios",
            "vtp mode transparent\nvlan 100\n private-vlan primary\nvlan 101\n private-vlan isolated\n private-vlan association 101\ninterface GigabitEthernet1/0/1\n switchport mode private-vlan host\n switchport private-vlan host-association 100 102\n",
        ),
        (
            "nxos",
            "feature private-vlan\nvlan 100\n private-vlan primary\nvlan 101\n private-vlan isolated\n private-vlan association 101\ninterface Ethernet1/1\n switchport mode private-vlan host\n switchport private-vlan host-association 100 101\n",
        ),
        (
            "eos",
            "vlan 101\n private-vlan isolated primary vlan 100\n",
        ),
    ],
)
def test_unresolved_port_vlan_and_feature_dependencies_fail(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize(
    "native",
    [
        "vtp mode transparent\nvlan 100\n private-vlan primary\nvlan 101\n private-vlan isolated\n private-vlan association 101\nvlan 102\n private-vlan community\n private-vlan association 101\n",
        "vtp mode transparent\nvlan 100\n private-vlan primary\nvlan 101-102\n private-vlan isolated\n private-vlan association 101-102\n",
        "vtp mode transparent\nvlan 100\n private-vlan primary\nvlan 101\n private-vlan isolated\n private-vlan association 100\n",
    ],
)
def test_duplicate_or_conflicting_secondary_associations_fail(native):
    with pytest.raises(ConfigError):
        parse("ios", native)


def test_profile_rebinding_is_rejected():
    native = "vtp mode transparent\nvlan 100\n private-vlan primary\n private-vlan association 101\nvlan 101\n private-vlan isolated\n"
    candidate = parse("ios", native)
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)


@pytest.mark.parametrize(
    "native",
    [
        "vlan 310\nvlan 311\n private-vlan isolated primary vlan 310\ninterface Ethernet3\n switchport access vlan 311\n",
        "vlan 310\nvlan 311\n private-vlan community primary vlan 310\ninterface Ethernet3\n switchport access vlan 311\n",
    ],
)
def test_eos_native_pvlan_vocabulary_is_supported(native):
    candidate = parse("eos", native)
    assert parse("eos", translate("eos", candidate)) == candidate


def test_eos_isolated_secondary_trunk_form_round_trips():
    native = (
        "vlan 310\n"
        "vlan 311\n"
        " private-vlan isolated primary vlan 310\n"
        "interface Ethernet4\n"
        " switchport mode trunk\n"
        " switchport trunk allowed vlan 310,311\n"
        " switchport trunk private-vlan secondary\n"
    )
    candidate = parse("eos", native)
    row = candidate["opennv-rosetta:device"]["private-vlan"]["pvlan-port"][0]
    assert row["role"] == "secondary-trunk"
    assert parse("eos", translate("eos", candidate)) == candidate


@pytest.mark.parametrize(
    "native",
    [
        "vlan 310\n private-vlan primary\n",
        "vlan 311\n private-vlan isolated\n private-vlan association 311\n",
        "interface Ethernet3\n switchport mode private-vlan host\n",
        "interface Ethernet3\n switchport private-vlan host-association 310 311\n",
        "interface Ethernet3\n switchport private-vlan mapping 310 311\n",
    ],
)
def test_eos_rejects_cisco_private_vlan_spellings(native):
    with pytest.raises(ConfigError):
        parse("eos", native)


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos"])
@pytest.mark.parametrize("role,binding", [("host", "mapping"), ("promiscuous", "host-association")])
def test_conflicting_cisco_role_and_binding_forms_fail(profile, role, binding):
    nx = profile == "nxos"
    feature = "feature private-vlan" if nx else "vtp mode transparent"
    port = "Ethernet1/9" if nx else "GigabitEthernet1/0/9"
    native = (
        f"{feature}\nvlan 310\n private-vlan primary\n private-vlan association 311\n"
        "vlan 311\n private-vlan isolated\n"
        f"interface {port}\n switchport mode private-vlan {role}\n"
        f" switchport private-vlan {binding} 310 311\n"
    )
    expected = "host-association" if role == "host" else "mapping"
    fixed = native.replace(f"{binding} 310 311", f"{expected} 310 311")
    candidate = parse(profile, fixed)
    assert parse(profile, translate(profile, candidate)) == candidate
    with pytest.raises(ConfigError):
        parse(profile, native)
