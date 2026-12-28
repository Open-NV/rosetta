"""Typed FlowSpec coverage through the public Rosetta candidate API."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, parse, translate
from opennv_rosetta.flowspec import validate
from opennv_rosetta.model import ConfigError

ROOT_DIR = Path(__file__).parents[2]
CASES = [
    (platform, case)
    for platform in ("eos", "iosxe", "iosxr", "vyos")
    for case in json.loads((ROOT_DIR / f"fixtures/research/{platform}.json").read_text())
    if case["id"] == f"{platform}-flowspec-af-typed"
]


@pytest.mark.parametrize("platform,case", CASES, ids=[case["id"] for _, case in CASES])
def test_research_af_activation_is_typed_and_round_trips(platform, case):
    candidate = parse(platform, case["native"])
    data = candidate[ROOT]["flowspec"]
    assert data["profile"] == platform
    assert any(row["family"] == "ipv4" for row in data["address-family"])
    assert parse(platform, translate(platform, candidate)) == candidate


def test_iosxe_flowspec_and_unicast_families_coexist_without_projection_loss():
    native = """router bgp 64512
 neighbor 192.0.2.2 remote-as 64513
 address-family ipv4 unicast
  neighbor 192.0.2.2 activate
 address-family ipv4 flowspec
  neighbor 192.0.2.2 activate
"""
    candidate = parse("iosxe", native)
    device = candidate[ROOT]
    assert device["flowspec"]["address-family"] == [
        {"family": "ipv4", "neighbor": "global"},
        {"family": "ipv4", "neighbor": "192.0.2.2"},
    ]
    assert device["routing"]["bgp"]["afi-safi"][0]["name"] == "ipv4-unicast"
    assert parse("iosxe", translate("iosxe", candidate)) == candidate


def test_eos_dual_family_peers_and_routed_ethernet_interface_round_trip():
    native = """router bgp 64512
   neighbor 192.0.2.64 remote-as 64513
   address-family flow-spec ipv4
      neighbor 192.0.2.64 activate
   neighbor 2001:db8::65 remote-as 64514
   address-family flow-spec ipv6
      neighbor 2001:db8::65 activate
interface Ethernet5
   flow-spec ipv4 ipv6
"""
    candidate = parse("eos", native)
    assert candidate[ROOT]["flowspec"] == {
        "profile": "eos",
        "address-family": [
            {"family": "ipv4", "neighbor": "global"},
            {"family": "ipv4", "neighbor": "192.0.2.64"},
            {"family": "ipv6", "neighbor": "global"},
            {"family": "ipv6", "neighbor": "2001:db8::65"},
        ],
        "interface": [{"name": "Ethernet5", "enabled": True}],
    }
    assert parse("eos", translate("eos", candidate)) == candidate


def test_omitted_flowspec_is_not_materialized():
    candidate = parse("iosxe", "router bgp 64512\n address-family ipv4 unicast\n")
    assert "flowspec" not in candidate[ROOT]


@pytest.mark.parametrize(
    "bad",
    [
        {"profile": "nxos", "address-family": [{"family": "ipv4", "neighbor": "global"}]},
        {"profile": "vyos", "address-family": [{"family": "ipv6", "neighbor": "global"}]},
        {
            "profile": "iosxe",
            "address-family": [
                {"family": "ipv4", "neighbor": "192.0.2.1"},
                {"family": "ipv4", "neighbor": "192.0.2.1"},
            ],
        },
        {"profile": "eos", "address-family": [{"family": "ipv4", "neighbor": "192.0.2.999"}]},
        {"profile": "iosxr", "interface": [{"name": "Ethernet1", "enabled": True}]},
    ],
)
def test_invalid_profiles_families_and_boundaries_are_rejected(bad):
    with pytest.raises(ConfigError):
        validate(bad)


def test_wrong_target_profile_is_rejected():
    candidate = parse("iosxe", "router bgp 64512\n address-family ipv4 flowspec\n")
    with pytest.raises(ConfigError):
        translate("iosxr", candidate)


def test_unmodeled_flowspec_syntax_is_rejected():
    with pytest.raises(ConfigError):
        parse(
            "iosxe",
            "router bgp 64512\n address-family ipv4 flowspec\n  neighbor 192.0.2.2 send-community\n",
        )


def test_eos_counter_polling_command_is_rejected_by_qualified_cli_profile():
    with pytest.raises(ConfigError):
        parse(
            "eos",
            "router bgp 64512\n address-family flow-spec ipv4\n  flow-spec counters poll interval 60 seconds\n",
        )


def test_eos_incomplete_bgp_monitoring_command_is_rejected():
    with pytest.raises(ConfigError):
        parse("eos", "router bgp 64512\n   monitoring bgp\n")


@pytest.mark.parametrize(
    "platform,native",
    [
        ("iosxe", "address-family ipv4 flowspec\n"),
        ("iosxe", "router bgp 65123\n address-family ipv4 extra flowspec\n"),
        ("eos", "router bgp 65123\n address-family flow-spec bogus ipv6\n"),
        (
            "eos",
            "router bgp 65123\n address-family flow-spec ipv4\n  neighbor 224.0.0.9 activate\n",
        ),
        ("eos", "interface Ethernet1\n switchport\n flow-spec ipv4 ipv6\n"),
        ("eos", "interface Ethernet1\n flow-spec ipv4 ipv6\n flow-spec ipv4 ipv6\n"),
        (
            "iosxr",
            "router bgp 65123\n address-family ipv4 unicast\n  address-family ipv4 flowspec\n",
        ),
        (
            "iosxr",
            "router bgp 65123\n address-family ipv6 flowspec\n address-family ipv6 flowspec\n",
        ),
        ("vyos", "set protocols bgp neighbor 192.0.2.1 address-family ipv4-flowspec\n"),
        (
            "vyos",
            "set protocols bgp system-as 65123\nset protocols bgp neighbor 192.0.2.1 address-family ipv4-flowspec unknown\n",
        ),
    ],
)
def test_invalid_context_or_duplicate_never_introduces_an_implicit_parent(platform, native):
    with pytest.raises(ConfigError):
        parse(platform, native)


def test_fragment_flags_missing_peer_and_never_invents_an_as_or_duplicate_exit():
    from opennv_rosetta import validate as validate_candidate
    from opennv_rosetta.references import check_references

    native = "router bgp 65123\n address-family ipv4 flowspec\n  neighbor 192.0.2.60 activate\n exit-address-family\n"
    model = parse("iosxe", native)
    assert [i.code for i in check_references(model)] == ["flowspec-neighbor"]
    text = translate("iosxe", model)
    assert text.count("router bgp ") == 1 and "router bgp 65123" in text
    assert "remote-as" not in text and text.count("exit-address-family") == 1
    assert parse("iosxe", text) == model
    del model[ROOT]["routing"]
    with pytest.raises(ConfigError):
        validate_candidate(model)


def test_xr_shared_peer_with_unicast_and_flowspec_keeps_single_neighbor_stanza():
    native = """router bgp 65100
 address-family ipv4 unicast
 address-family ipv4 flowspec
 neighbor 192.0.2.3
  remote-as 65101
  address-family ipv4 unicast
  address-family ipv4 flowspec
"""
    model = parse("iosxr", native)
    result = translate("iosxr", model)
    assert result.count("neighbor 192.0.2.3") == result.count("router bgp ") == 1
    assert parse("iosxr", result) == model
    del model[ROOT]["routing"]["bgp"]["neighbor"]
    with pytest.raises(ConfigError):
        translate("iosxr", model)
