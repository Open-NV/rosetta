"""Strict VyOS IPv4 BGP redistribution projection and route-map references."""

from copy import deepcopy

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.references import check_references
from opennv_rosetta.render import translate

BASE = "set protocols bgp system-as 64512\n"


@pytest.mark.parametrize("source", ["connected", "static"])
@pytest.mark.parametrize("with_map", [False, True])
def test_redistribution_roundtrips_on_vyos(source, with_map):
    map_name = "DOC-REDIST" if with_map else None
    text = BASE + f"set protocols bgp address-family ipv4-unicast redistribute {source}"
    if map_name:
        text += f" route-map {map_name}"
    text += "\n"
    if map_name:
        text += (
            "set policy route-map DOC-REDIST rule 10 action permit\n"
            "set policy route-map DOC-REDIST rule 10 match ip address prefix-list DOC-STATIC\n"
            "set policy prefix-list DOC-STATIC rule 10 action permit\n"
            "set policy prefix-list DOC-STATIC rule 10 prefix 198.51.100.0/24\n"
        )
    candidate = parse("vyos", text)
    family = next(
        row
        for row in candidate["opennv-rosetta:device"]["routing"]["bgp"]["afi-safi"]
        if row["name"] == "ipv4-unicast"
    )
    expected = {"name": "ipv4-unicast", "profile": "vyos", f"redistribute-{source}": True}
    if map_name:
        expected[f"redistribute-{source}-route-map"] = map_name
        assert not check_references(candidate)
    assert family == expected
    assert parse("vyos", translate("vyos", candidate)) == candidate


@pytest.mark.parametrize(
    "text",
    [
        BASE
        + "set protocols bgp address-family ipv4-unicast redistribute static\n"
        + "set protocols bgp address-family ipv4-unicast redistribute static route-map DOC-REDIST\n",
        BASE
        + "set protocols bgp address-family ipv4-unicast redistribute connected\n"
        + "set protocols bgp address-family ipv4-unicast redistribute connected\n",
    ],
)
def test_duplicate_source_is_rejected(text):
    with pytest.raises(ConfigError, match="Duplicate BGP redistribution"):
        parse("vyos", text)


def test_unresolved_map_and_invalid_source_are_rejected_or_reported():
    unresolved = parse(
        "vyos",
        BASE
        + "set protocols bgp address-family ipv4-unicast redistribute static route-map MISSING\n",
    )
    assert {issue.code for issue in check_references(unresolved)} == {"bgp-route-map"}
    with pytest.raises(ConfigError):
        parse("vyos", BASE + "set protocols bgp address-family ipv4-unicast redistribute ospf\n")


@pytest.mark.parametrize("platform", ["iosxe", "eos", "nxos", "iosxr"])
def test_vyos_redistribution_is_not_accepted_for_other_platforms(platform):
    text = BASE + "set protocols bgp address-family ipv4-unicast redistribute static\n"
    with pytest.raises(ConfigError):
        parse(platform, text)


def test_vyos_profile_binding_blocks_cross_platform_render():
    candidate = parse(
        "vyos",
        BASE + "set protocols bgp address-family ipv4-unicast redistribute connected\n",
    )
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)


@pytest.mark.parametrize(
    "mutation",
    [
        lambda family: family.pop("profile"),
        lambda family: family.update(profile="iosxe"),
        lambda family: family.update(name="ipv6-unicast"),
        lambda family: family.update(**{"redistribute-static": False}),
    ],
    ids=["missing-profile", "wrong-profile", "wrong-family", "false-leaf"],
)
def test_injected_redistribution_model_cannot_be_silently_dropped(mutation):
    valid = parse(
        "vyos",
        BASE + "set protocols bgp address-family ipv4-unicast redistribute static\n",
    )
    injected = deepcopy(valid)
    family = injected["opennv-rosetta:device"]["routing"]["bgp"]["afi-safi"][0]
    mutation(family)
    for target in ("vyos", "eos"):
        with pytest.raises(ConfigError):
            translate(target, injected)
