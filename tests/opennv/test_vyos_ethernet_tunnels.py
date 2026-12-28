"""Strict isolated tests for VyOS Ethernet-only GENEVE and GRETAP tunnels."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate, validate
from opennv_rosetta.vyos_paths import require_valid

REPO = Path(__file__).parents[2]
CASES = [
    r
    for r in json.loads((REPO / "fixtures/research/vyos.json").read_text())
    if r["id"].startswith(("vyos-geneve-", "vyos-gretap-", "vyos-ip6gretap-"))
]


def roundtrip(native):
    require_valid(native)
    candidate = parse("vyos", native)
    rendered = translate("vyos", candidate)
    require_valid(rendered)
    assert parse("vyos", rendered) == candidate
    return candidate


@pytest.mark.parametrize("case", CASES, ids=lambda row: row["id"])
def test_research_cases_pass_pinned_path_and_roundtrip(case):
    device = roundtrip(case["native"])[ROOT]
    assert any(
        "vyos-ethernet-tunnel" in row.get("config", {}) for row in device["interfaces"]["interface"]
    )


def test_geneve_dual_stack_bridge_and_gretap_membership_are_scoped():
    native = (
        "set interfaces geneve gnv21 remote 192.0.2.21\n"
        "set interfaces geneve gnv21 vni 40021\n"
        "set interfaces geneve gnv21 address 198.51.100.1/24\n"
        "set interfaces geneve gnv21 address 2001:db8:21::1/64\n"
        "set interfaces tunnel tun21 encapsulation ip6gretap\n"
        "set interfaces tunnel tun21 source-address 2001:db8:ffff::21\n"
        "set interfaces tunnel tun21 remote 2001:db8:ffff::22\n"
        "set interfaces geneve gnv22 remote 192.0.2.22\n"
        "set interfaces geneve gnv22 vni 40022\n"
        "set interfaces bridge br21 member interface gnv22\n"
        "set interfaces bridge br21 member interface tun21\n"
    )
    device = roundtrip(native)[ROOT]
    interfaces = {row["name"]: row["config"] for row in device["interfaces"]["interface"]}
    assert interfaces["gnv21"]["address"] == ["198.51.100.1/24", "2001:db8:21::1/64"]
    assert interfaces["gnv22"]["vyos-ethernet-tunnel"]["encapsulation"] == "geneve"
    assert interfaces["tun21"]["vyos-ethernet-tunnel"]["encapsulation"] == "ip6gretap"
    bridge = next(row for row in device["interfaces"]["interface"] if row["name"] == "br21")
    assert bridge["config"]["vyos-bridge"]["bridge-member"] == [
        {"interface": "gnv22", "explicit-member": True},
        {"interface": "tun21", "explicit-member": True},
    ]


@pytest.mark.parametrize(
    "native",
    [
        "set interfaces geneve gnv1 vni 16777216\nset interfaces geneve gnv1 remote 192.0.2.1\n",
        "set interfaces geneve gnv1 vni 01\nset interfaces geneve gnv1 remote 192.0.2.1\n",
        "set interfaces geneve gnv1 vni 10\nset interfaces geneve gnv1 vni 11\nset interfaces geneve gnv1 remote 192.0.2.1\n",
        "set interfaces geneve gnv1 vni 10\nset interfaces geneve gnv1 remote 239.0.0.1\n",
        "set interfaces geneve gnv1 vni 10\nset interfaces geneve gnv1 remote 192.0.2.1\nset interfaces geneve gnv1 mac ff:00:00:00:00:01\n",
        "set interfaces tunnel tun1 encapsulation gretap\nset interfaces tunnel tun1 source-address 198.51.100.1\nset interfaces tunnel tun1 remote 198.51.100.1\n",
        "set interfaces tunnel tun1 encapsulation gretap\nset interfaces tunnel tun1 source-address 2001:db8::1\nset interfaces tunnel tun1 remote 2001:db8::2\n",
        "set interfaces tunnel gnv1 encapsulation gretap\nset interfaces tunnel gnv1 source-address 192.0.2.1\nset interfaces tunnel gnv1 remote 192.0.2.2\n",
        "set interfaces geneve tun1 vni 10\nset interfaces geneve tun1 remote 192.0.2.2\n",
        "set interfaces geneve gnv1 vni 10\nset interfaces geneve gnv1 remote 192.0.2.1\nset interfaces geneve gnv1 address 0.0.0.0/0\n",
        "set interfaces tunnel tun1 encapsulation ip6gretap\nset interfaces tunnel tun1 source-address 2001:db8::1\nset interfaces tunnel tun1 remote 2001:db8::2\nset interfaces tunnel tun1 encapsulation gretap\n",
    ],
)
def test_malformed_ambiguous_or_invalid_tunnel_input_fails_closed(native):
    with pytest.raises(ConfigError):
        parse("vyos", native)


def test_geneve_and_gretap_profiles_do_not_claim_routed_gre_or_other_profiles():
    with pytest.raises(ConfigError):
        parse("vyos", "set interfaces tunnel tun7 encapsulation gre\n")
    candidate = parse(
        "vyos",
        "set interfaces geneve gnv7 vni 7\nset interfaces geneve gnv7 remote 192.0.2.7\n",
    )
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)


@pytest.mark.parametrize(
    "data",
    [
        {"vyos-ethernet-tunnel": {"encapsulation": "geneve", "remote": "192.0.2.1", "vni": True}},
        {
            "vyos-ethernet-tunnel": {
                "encapsulation": "geneve",
                "remote": "192.0.2.1",
                "vni": 16777216,
            }
        },
        {
            "vyos-ethernet-tunnel": {"encapsulation": "geneve", "remote": "192.0.2.1", "vni": 1},
            "mtu": 1199,
        },
        {
            "vyos-ethernet-tunnel": {
                "encapsulation": "ip6gretap",
                "source-address": "192.0.2.1",
                "remote": "192.0.2.2",
            }
        },
        {
            "vyos-ethernet-tunnel": {
                "encapsulation": "geneve",
                "remote": "192.0.2.1",
                "vni": 1,
                "source-address": "192.0.2.2",
            }
        },
        {
            "vyos-ethernet-tunnel": {"encapsulation": "geneve", "remote": "192.0.2.1", "vni": 1},
            "enabled": True,
        },
        {
            "vyos-ethernet-tunnel": {"encapsulation": "geneve", "remote": "192.0.2.1", "vni": 1},
            "address": ["192.0.2.1/24", "192.0.2.1/24"],
        },
    ],
)
def test_invalid_typed_tunnel_data_fails_closed(data):
    name = "gnv1" if data["vyos-ethernet-tunnel"]["encapsulation"] == "geneve" else "tun1"
    candidate = {
        ROOT: {"interfaces": {"interface": [{"name": name, "config": {"name": name, **data}}]}}
    }
    with pytest.raises(ConfigError):
        validate(candidate)


def test_vni_range_matches_pinned_vyos_definition():
    native = "set interfaces geneve gnv99 vni {}\nset interfaces geneve gnv99 remote 192.0.2.99\n"
    for value in (0, 16777214):
        device = roundtrip(native.format(value))[ROOT]
        assert (
            device["interfaces"]["interface"][0]["config"]["vyos-ethernet-tunnel"]["vni"] == value
        )
    with pytest.raises(ConfigError):
        parse("vyos", native.format(16777215))
