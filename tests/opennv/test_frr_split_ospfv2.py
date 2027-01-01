from __future__ import annotations

from dataclasses import replace

import pytest

from opennv_rosetta.frr_split import (
    FrrSplitConfig,
    OspfInterface,
    OspfRouter,
    parse_frr_split,
    render_frr_split,
    validate_frr_split,
)
from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_frr_routing import parse, render, validate

SOURCE = (
    "interface Ethernet0\n"
    " ip ospf area 0.0.0.0\n"
    " ip ospf cost 30\n"
    "!\n"
    "router ospf\n"
    " ospf router-id 192.0.2.1\n"
    " maximum-paths 8\n"
    " passive-interface Ethernet0\n"
    "!\n"
)


def test_ospfv2_split_file_round_trip_and_typed_fields():
    config = parse_frr_split(SOURCE)
    assert config.ospf_interfaces == (OspfInterface("Ethernet0", "0.0.0.0", 30),)
    assert config.ospf_router == OspfRouter("192.0.2.1", 8, ("Ethernet0",))
    assert render_frr_split(config) == SOURCE
    assert parse_frr_split(render_frr_split(config)) == config


def test_ospfv2_optional_command_order_is_canonical_and_multi_protocol_interfaces_survive():
    source = (
        "interface Ethernet0\n"
        " ip ospf cost 30\n"
        " ipv6 ospf6 cost 40\n"
        " ip ospf area 0.0.0.0\n"
        " ipv6 ospf6 area 0.0.0.0\n"
        "!\n"
        "router ospf\n"
        " passive-interface Ethernet0\n"
        " maximum-paths 8\n"
        " ospf router-id 192.0.2.1\n"
        "!\n"
        "router ospf6\n"
        " ospf6 router-id 192.0.2.2\n"
        "!\n"
    )
    config = parse_frr_split(source)
    rendered = render_frr_split(config)
    assert " ip ospf area 0.0.0.0\n ip ospf cost 30\n" in rendered
    assert " maximum-paths 8\n passive-interface Ethernet0\n" in rendered
    assert config.ospf_interfaces == (OspfInterface("Ethernet0", "0.0.0.0", 30),)
    assert config.ospf6_interfaces[0].name == "Ethernet0"
    assert parse_frr_split(rendered) == config


@pytest.mark.parametrize("maximum", [1, 64])
def test_maximum_paths_inclusive_range(maximum):
    text = SOURCE.replace("maximum-paths 8", f"maximum-paths {maximum}")
    assert parse_frr_split(text).ospf_router.maximum_paths == maximum


@pytest.mark.parametrize(
    "source",
    [
        SOURCE.replace("maximum-paths 8", "maximum-paths 0"),
        SOURCE.replace("maximum-paths 8", "maximum-paths 65"),
        SOURCE.replace("maximum-paths 8", "maximum-paths 08"),
        SOURCE.replace("maximum-paths 8", "maximum-paths 8\n maximum-paths 8"),
        SOURCE.replace("passive-interface Ethernet0", "passive-interface Ethernet9"),
        SOURCE.replace("ospf router-id 192.0.2.1", "ospf router-id 192.0.2.999"),
        SOURCE.replace(" ip ospf area 0.0.0.0\n", ""),
        SOURCE.replace(" ip ospf cost 30", " ip ospf cost 65536"),
        SOURCE.replace("router ospf", "router ospf\n ospf router-id 192.0.2.2"),
        SOURCE.replace("router ospf", "router ospf6"),
        SOURCE.replace("passive-interface Ethernet0", "passive-interface default"),
    ],
)
def test_unsupported_or_invalid_ospfv2_is_rejected(source):
    with pytest.raises(ConfigError):
        parse_frr_split(source)


def test_ospfv2_structured_profile_round_trip():
    candidate = parse(SOURCE)
    validate(candidate)
    assert render(candidate) == SOURCE
    assert parse(render(candidate)) == candidate


@pytest.mark.parametrize(
    "mutate",
    [
        lambda candidate: candidate["opennv-sonic-frr-routing:routing-config"][
            "ospf-router"
        ].update({"maximum-paths-typo": 8}),
        lambda candidate: candidate["opennv-sonic-frr-routing:routing-config"][
            "ospf-router"
        ].update({"maximum-paths": True}),
        lambda candidate: candidate["opennv-sonic-frr-routing:routing-config"][
            "ospf-router"
        ].update({"passive-interfaces": ["bad-name"]}),
    ],
)
def test_structured_profile_rejects_unknown_and_invalid_ospfv2_fields(mutate):
    candidate = parse(SOURCE)
    mutate(candidate)
    with pytest.raises(ConfigError):
        validate(candidate)


def test_invalid_typed_ospfv2_profiles_are_rejected():
    valid = parse_frr_split(SOURCE)
    invalid = (
        replace(valid, ospf_router=OspfRouter("bad", 8, ("Ethernet0",))),
        replace(valid, ospf_router=OspfRouter("192.0.2.1", 65, ("Ethernet0",))),
        replace(valid, ospf_router=OspfRouter("192.0.2.1", 8, ("Ethernet9",))),
        FrrSplitConfig(
            ospf_interfaces=(OspfInterface("Ethernet0", "0.0.0.0", 0),),
            ospf_router=OspfRouter("192.0.2.1"),
        ),
        FrrSplitConfig(ospf_interfaces=(OspfInterface("Ethernet0", "0.0.0.0"),)),
    )
    for config in invalid:
        with pytest.raises(ConfigError):
            validate_frr_split(config)
