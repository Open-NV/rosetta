"""Typed BGP-LS AF and IOS XE OSPF topology distribution."""

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate

XE = """router ospf 10
 distribute link-state instance-id 33 throttle 6
router bgp 64512
 neighbor 192.0.2.2 remote-as 64512
 address-family link-state link-state
  neighbor 192.0.2.2 activate
 exit-address-family
"""
XR = """router bgp 64512
 neighbor 192.0.2.70
  remote-as 64513
  address-family link-state link-state
"""


def test_iosxe_link_state_round_trip_preserves_owners():
    model = parse("iosxe", XE)
    device = model[ROOT]
    ospf = device["routing"]["ospfv2-process"][0]
    bgp = device["routing"]["bgp"]
    assert ospf["iosxe-bgp-ls"] == {"instance-id": 33, "throttle": 6}
    assert bgp["neighbor"][0]["config"]["remote-as"] == 64512
    assert bgp["afi-safi"][0]["name"] == "link-state-link-state"
    assert parse("iosxe", translate("iosxe", model)) == model


def test_iosxr_link_state_neighbor_round_trip():
    model = parse("iosxr", XR)
    assert (
        model[ROOT]["routing"]["bgp"]["neighbor"][0]["neighbor-afi-safi"][0]["name"]
        == "link-state-link-state"
    )
    assert parse("iosxr", translate("iosxr", model)) == model


@pytest.mark.parametrize(
    "platform,cli", [("ios", XE), ("iosxe_sdwan", XE), ("nxos", XE), ("iosxe", XR)]
)
def test_wrong_platforms_rejected(platform, cli):
    with pytest.raises(ConfigError):
        parse(platform, cli)


@pytest.mark.parametrize(
    "line",
    [
        "distribute link-state instance-id 31",
        "distribute link-state instance-id 4294967296",
        "distribute link-state throttle 3601",
        "distribute link-state throttle 0",
        "distribute link-state throttle 1 instance-id 32",
        "distribute link-state instance-id 32\n distribute link-state instance-id 33",
        "distribute link-state instance-id 32\nrouter ospf 11\n distribute link-state instance-id 32",
    ],
)
def test_distribution_bounds_and_duplicates(line):
    with pytest.raises(ConfigError):
        parse("iosxe", "router ospf 10\n " + line + "\n")


def test_link_state_peer_requires_existing_neighbor_and_rejects_duplicate_family():
    with pytest.raises(ConfigError):
        parse("iosxe", XE.replace(" neighbor 192.0.2.2 remote-as 64512\n", ""))
    duplicate = XE.replace(
        " exit-address-family", "  neighbor 192.0.2.2 activate\n exit-address-family"
    )
    with pytest.raises(ConfigError):
        parse("iosxe", duplicate)


def test_wrong_ospf_parent_and_cross_profile_model_are_rejected():
    with pytest.raises(ConfigError):
        parse("iosxe", "router ospf 10\n area 0\n  distribute link-state instance-id 2\n")
    model = parse("iosxr", XR)
    model[ROOT]["routing"]["bgp"]["neighbor"][0]["neighbor-afi-safi"][0]["profile"] = "nxos"
    with pytest.raises(ConfigError):
        translate("iosxr", model)


@pytest.mark.parametrize(
    "suffix", ["", " instance-id 32", " throttle 3600", " instance-id 4294967295 throttle 1"]
)
def test_ospf_topology_export_uses_documented_ospf_units(suffix):
    cli = "router ospf 22\n distribute link-state" + suffix + "\n"
    assert translate("iosxe", parse("iosxe", cli)) == cli + "!\n"


def test_nexus_topology_peer_shares_existing_process_and_preserves_unicast():
    from opennv_rosetta import check_device

    cli = (
        "router bgp 64512\n address-family link-state\n"
        " neighbor 192.0.2.7\n  remote-as 64513\n  address-family ipv4 unicast\n  address-family link-state\n"
        " neighbor 192.0.2.8\n  remote-as 64514\n  address-family ipv4 unicast\n"
    )
    model = parse("nxos", cli)
    rendered = translate("nxos", model)
    assert rendered.count("router bgp ") == 1
    assert rendered.count("address-family link-state") == 2
    assert rendered.count("address-family ipv4 unicast") == 2
    assert parse("nxos", rendered) == model
    assert (
        "bgp-link-state-export-and-collector-review-required"
        in check_device("nxos", cli).candidate.issues
    )
    with pytest.raises(ConfigError):
        parse("nxos", cli.replace(" address-family link-state\n", "", 1))
    with pytest.raises(ConfigError):
        parse("nxos", cli + "  address-family link-state\n  address-family link-state\n")
    with pytest.raises(ConfigError):
        translate("iosxr", model)


def test_link_state_only_accepts_explicitly_modeled_fields():
    from opennv_rosetta import validate

    model = parse("iosxe", XE)
    model[ROOT]["routing"]["bgp"]["afi-safi"][0]["network"] = ["2001:db8::/64"]
    with pytest.raises(ConfigError):
        validate(model)
    with pytest.raises(ConfigError):
        parse("iosxe", XE.replace("  neighbor 192.0.2.2 activate", "  network 2001:db8::/64"))


IS_BASE = "router isis EDGE\n net 49.0001.0000.0000.0102.00\n"


@pytest.mark.parametrize(
    "tail,expected",
    [
        ("", {}),
        (" level-1", {"level": "level-1"}),
        (" instance-id 32", {"instance-id": 32}),
        (" instance-id 4294967294", {"instance-id": 4294967294}),
        (" throttle 5", {"throttle": 5}),
        (" throttle 20", {"throttle": 20}),
    ],
)
def test_isis_export_scope(tail, expected):
    from opennv_rosetta import check_device

    source = IS_BASE + " distribute link-state" + tail + "\n"
    model = parse("iosxe", source + XE)
    routing = model[ROOT]["routing"]
    assert routing["isis-process"][0]["iosxe-bgp-ls"] == expected
    assert routing["ospfv2-process"][0]["iosxe-bgp-ls"] == {"instance-id": 33, "throttle": 6}
    assert parse("iosxe", translate("iosxe", model)) == model
    assert (
        "bgp-link-state-export-and-collector-review-required"
        in check_device("iosxe", source).candidate.issues
    )
    with pytest.raises(ConfigError):
        translate("ios", model)


@pytest.mark.parametrize(
    "tail",
    [
        "instance-id 31",
        "instance-id 4294967295",
        "throttle 4",
        "throttle 21",
        "instance-id 32 throttle 6",
        "throttle 10\n distribute link-state",
        "level-2",
    ],
)
def test_isis_export_has_its_own_bounds(tail):
    with pytest.raises(ConfigError):
        parse("iosxe", IS_BASE + " distribute link-state " + tail + "\n")


def test_isis_export_invalid_edits():
    from opennv_rosetta import validate

    model = parse("iosxe", IS_BASE + " distribute link-state level-1\n")
    proc = model[ROOT]["routing"]["isis-process"][0]
    proc["level"] = "level-2-only"
    with pytest.raises(ConfigError):
        validate(model)
    del proc["level"]
    proc["iosxe-bgp-ls"]["instance-id"] = 32
    with pytest.raises(ConfigError):
        validate(model)
    proc["iosxe-bgp-ls"] = {}
    proc["profile"] = "ios"
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize("platform", ["ios", "iosxe_sdwan", "iosxr", "nxos", "eos"])
def test_isis_export_is_autonomous_xe_only(platform):
    with pytest.raises(ConfigError):
        parse(platform, IS_BASE + " distribute link-state\n")
