from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from opennv_rosetta.frr_split import (
    FrrSplitConfig,
    IsisInterface,
    IsisRouter,
    NexthopGroup,
    Ospf6Interface,
    Ospf6Router,
    PbrAttachment,
    PbrMap,
    parse_frr_split,
    render_frr_split,
    validate_frr_split,
)
from opennv_rosetta.model import ConfigError

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "lab" / "sonic" / "split" / "cases.json"


def test_every_captured_positive_and_rejected_probe_case():
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    assert len(cases) == 9
    for case in cases:
        if case["expect_syntax"]:
            config = parse_frr_split(case["native"])
            assert parse_frr_split(render_frr_split(config)) == config
        else:
            with pytest.raises(ConfigError):
                parse_frr_split(case["native"])


def test_protocol_and_policy_references_are_typed():
    ospf = parse_frr_split(
        "interface Ethernet0\n ipv6 ospf6 area 0.0.0.0\n ipv6 ospf6 cost 30\n!\n"
        "router ospf6\n ospf6 router-id 192.0.2.10\n!\n"
    )
    assert ospf.ospf6_interfaces == (Ospf6Interface("Ethernet0", "0.0.0.0", 30),)
    assert ospf.ospf6_router == Ospf6Router("192.0.2.10")

    isis = parse_frr_split(
        "interface Ethernet0\n ipv6 router isis LAB6\n isis network point-to-point\n!\n"
        "router isis LAB6\n net 49.0001.0000.0000.0002.00\n"
        " topology ipv6-unicast\n metric-style wide\n!\n"
    )
    assert isis.isis_interfaces == (IsisInterface("Ethernet0", "LAB6", True, True),)
    assert isis.isis_router == IsisRouter(
        "LAB6", "49.0001.0000.0000.0002.00", metric_style="wide", ipv6_unicast=True
    )

    pbr = parse_frr_split(
        "nexthop-group LAB-NH\n nexthop 192.0.2.1 Ethernet0\n!\n"
        "pbr-map LAB-IN seq 10\n match src-ip 198.51.100.0/24\n"
        " set nexthop-group LAB-NH\n!\n"
        "interface Ethernet0\n pbr-policy LAB-IN\n!\n"
    )
    assert pbr.nexthop_groups == (NexthopGroup("LAB-NH", (("192.0.2.1", "Ethernet0"),)),)
    assert pbr.pbr_maps == (
        PbrMap("LAB-IN", 10, "src-ip", "198.51.100.0/24", "nexthop-group", "LAB-NH"),
    )
    assert pbr.pbr_attachments == (PbrAttachment("Ethernet0", "LAB-IN"),)


@pytest.mark.parametrize(
    "source",
    [
        "interface Ethernet0\n ipv6 ospf6 cost 0\n!\nrouter ospf6\n ospf6 router-id 192.0.2.1\n!\n",
        "interface Ethernet0\n ipv6 ospf6 area 0.0.0.0\n!\nrouter ospf6\n ospf6 router-id 192.0.2.999\n!\n",
        "interface Ethernet0\n ipv6 ospf6 area 0.0.0.0\n!\nrouter ospf6\n ospf6 router-id 192.0.2.1\n ospf6 router-id 192.0.2.2\n!\n",
        "interface Ethernet0\n ip router isis OTHER\n!\nrouter isis LAB\n net 49.0001.0000.0000.0001.00\n!\n",
        "interface Ethernet0\n ip router isis LAB\n!\nrouter isis LAB\n net 49.0001.1000.0000.0001.10\n!\n",
        "router isis LAB\n net 49.0001.0000.0000.0001.00\n is-type level-3\n!\n",
        "router isis LAB\n net 49.0001.0000.0000.0001.00\n topology ipv4-unicast\n!\n",
        "pbr-map LAB seq 0\n match src-ip 198.51.100.0/24\n set nexthop 192.0.2.1 Ethernet0\n!\ninterface Ethernet0\n pbr-policy LAB\n!\n",
        "pbr-map LAB seq 701\n match src-ip 198.51.100.0/24\n set nexthop 192.0.2.1 Ethernet0\n!\ninterface Ethernet0\n pbr-policy LAB\n!\n",
        "pbr-map LAB seq 10\n match src-ip 198.51.100.1/24\n set nexthop 192.0.2.1 Ethernet0\n!\ninterface Ethernet0\n pbr-policy LAB\n!\n",
        "nexthop-group NH\n nexthop 192.0.2.1 Ethernet0\n!\npbr-map LAB seq 10\n match dst-ip 2001:db8::/32\n set nexthop-group MISSING\n!\ninterface Ethernet0\n pbr-policy LAB\n!\n",
        "pbr-map LAB seq 10\n match dst-ip 2001:db8::/32\n set nexthop 192.0.2.1 Ethernet0\n!\ninterface Ethernet0\n pbr-policy MISSING\n!\n",
        "interface Serial0\n ipv6 ospf6 area 0.0.0.0\n!\nrouter ospf6\n ospf6 router-id 192.0.2.1\n!\n",
        "router ospf6\n  ospf6 router-id 192.0.2.1\n!\n",
        "router isis LAB\n net 49.0001.0000.0000.0001.00\n\tmetric-style wide\n!\n",
        "interface Ethernet0\n ipv6 ospf6 rosetta-invalid\n!\nrouter ospf6\n ospf6 router-id 192.0.2.1\n!\n",
    ],
)
def test_bad_values_references_context_and_unknown_statements_fail_closed(source):
    with pytest.raises(ConfigError):
        parse_frr_split(source)


def test_invalid_typed_profiles_are_rejected():
    good = parse_frr_split(
        "interface Ethernet0\n ipv6 ospf6 area 0.0.0.0\n!\n"
        "router ospf6\n ospf6 router-id 192.0.2.1\n!\n"
    )
    invalid = [
        FrrSplitConfig(
            ospf6_interfaces=(Ospf6Interface("Serial0", "0.0.0.0"),), ospf6_router=good.ospf6_router
        ),
        replace(good, ospf6_router=Ospf6Router("bad")),
        FrrSplitConfig(
            isis_interfaces=(IsisInterface("Ethernet0", "NOPE"),),
            isis_router=IsisRouter("LAB", "49.0001.0000.0000.0001.00"),
        ),
        FrrSplitConfig(nexthop_groups=(NexthopGroup("EMPTY", ()),)),
        FrrSplitConfig(
            pbr_maps=(
                PbrMap("P", 701, "src-ip", "192.0.2.0/24", "nexthop", "192.0.2.1", "Ethernet0"),
            ),
            pbr_attachments=(PbrAttachment("Ethernet0", "P"),),
        ),
    ]
    for config in invalid:
        with pytest.raises(ConfigError):
            validate_frr_split(config)


@pytest.mark.parametrize("name", ["Serial0", "ATM0", "pppoe0", "Ethernet0.0", "eth01", "eth1/1"])
def test_interface_subset_excludes_legacy_or_unprobed_media(name):
    with pytest.raises(ConfigError):
        parse_frr_split(
            f"interface {name}\n ipv6 ospf6 area 0.0.0.0\n!\n"
            "router ospf6\n ospf6 router-id 192.0.2.1\n!\n"
        )


def test_lowest_tagged_ethernet_interface_round_trips():
    source = (
        "interface Ethernet0.1\n ipv6 ospf6 area 0.0.0.0\n!\n"
        "router ospf6\n ospf6 router-id 192.0.2.1\n!\n"
    )
    config = parse_frr_split(source)
    assert config.ospf6_interfaces[0].name == "Ethernet0.1"
    assert parse_frr_split(render_frr_split(config)) == config


def test_unbound_point_to_point_is_not_lost_in_an_ospf_stanza():
    with pytest.raises(ConfigError):
        parse_frr_split(
            "interface Ethernet0\n ipv6 ospf6 area 0.0.0.0\n isis network point-to-point\n!\n"
            "router ospf6\n ospf6 router-id 192.0.2.1\n!\n"
        )


@pytest.mark.parametrize("style", ["narrow", "wide", "transition"])
def test_isis_metric_mode_without_explicit_point_to_point(style):
    source = (
        "interface Ethernet0\n ip router isis LAB\n!\n"
        f"router isis LAB\n net 49.0001.0000.0000.0001.00\n metric-style {style}\n!\n"
    )
    config = parse_frr_split(source)
    assert parse_frr_split(render_frr_split(config)) == config
    with pytest.raises(ConfigError):
        parse_frr_split(source.replace("0001.00", "0001.01"))


def test_duplicate_typed_policy_and_disjoint_nexthop_family():
    source = next(
        c["native"]
        for c in json.loads(CASES.read_text())
        if c["id"] == "split-pbr-ipv4-source-group"
    )
    config = parse_frr_split(source)
    with pytest.raises(ConfigError):
        render_frr_split(replace(config, pbr_maps=config.pbr_maps * 2))
    with pytest.raises(ConfigError):
        parse_frr_split(source.replace("192.0.2.1 Ethernet0", "2001:db8::1 Ethernet0"))


def test_isis_default_ethernet_mode_and_default_metric():
    source = "interface Ethernet0\n ip router isis LAB\n!\nrouter isis LAB\n net 49.0001.0000.0000.0001.00\n!\n"
    assert render_frr_split(parse_frr_split(source)) == source
