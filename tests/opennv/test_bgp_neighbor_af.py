import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate

CASES = [
    (
        "iosxr",
        "route-policy",
        "router bgp 64512\n"
        " neighbor 192.0.2.2\n"
        "  remote-as 64513\n"
        "  address-family ipv4 unicast\n"
        "   route-policy EDGE-IN in\n"
        "   route-policy EDGE-OUT out\n"
        " neighbor 2001:db8::2\n"
        "  remote-as 64514\n"
        "  address-family ipv6 unicast\n"
        "   route-policy V6-IN in\n",
    ),
    (
        "nxos",
        "route-map",
        "router bgp 64512\n"
        " neighbor 192.0.2.3\n"
        "  remote-as 64513\n"
        "  address-family ipv4 unicast\n"
        "   route-map EDGE-IN in\n"
        "   route-map EDGE-OUT out\n"
        " neighbor 2001:db8::3\n"
        "  remote-as 64514\n"
        "  address-family ipv6 unicast\n"
        "   route-map V6-IN in\n",
    ),
]


@pytest.mark.parametrize(("platform", "policy", "source"), CASES)
def test_neighbor_unicast_address_families_round_trip(platform, policy, source):
    candidate = parse(platform, source)
    rows = candidate[ROOT]["routing"]["bgp"]["neighbor"]
    assert len(rows) == 2
    assert rows[0]["neighbor-afi-safi"][0]["config"] == {
        "activate": True,
        f"{policy}-in": "EDGE-IN",
        f"{policy}-out": "EDGE-OUT",
    }
    rendered = translate(platform, candidate)
    assert parse(platform, rendered) == candidate


@pytest.mark.parametrize(
    ("platform", "bad"),
    [
        ("iosxr", "route-map EDGE in"),
        ("nxos", "route-policy EDGE in"),
        ("iosxr", "neighbor 192.0.2.1 activate"),
        ("nxos", "route-map EDGE sideways"),
    ],
)
def test_neighbor_af_rejects_unknown_or_wrong_profile_syntax(platform, bad):
    source = (
        "router bgp 64512\n neighbor 192.0.2.1\n  remote-as 64513\n"
        "  address-family ipv4 unicast\n   " + bad + "\n"
    )
    with pytest.raises(ConfigError):
        parse(platform, source)


def test_conflicting_neighbor_af_policy_rejected():
    base = (
        "router bgp 64512\n neighbor 192.0.2.1\n  remote-as 64513\n  address-family ipv4 unicast\n"
    )
    with pytest.raises(ConfigError):
        parse("iosxr", base + "   route-policy FIRST in\n   route-policy SECOND in\n")
    with pytest.raises(ConfigError):
        parse("nxos", base + "   route-map FIRST out\n   route-map SECOND out\n")


def test_neighbor_af_is_profile_bound_for_translation():
    candidate = parse("iosxr", CASES[0][2])
    with pytest.raises(ConfigError):
        translate("nxos", candidate)


def test_nested_and_global_af_peer_representations_conflict():
    xr = parse("iosxr", CASES[0][2])
    other = parse(
        "ios",
        "router bgp 64512\n neighbor 192.0.2.2 remote-as 64513\n"
        " address-family ipv4\n  neighbor 192.0.2.2 activate\n",
    )
    with pytest.raises(ConfigError):
        merge(xr, other)


def test_compact_nexus_header_and_edit_do_not_replace_other_family():
    source = """router bgp 64512
 neighbor 192.0.2.5 remote-as 64513
  address-family ipv4 unicast
   route-map INBOUND in
  address-family ipv6 unicast
   route-map OUTBOUND out
"""
    patch = """router bgp 64512
 neighbor 192.0.2.5 remote-as 64513
  address-family ipv4 unicast
   route-map REVISED out
"""
    candidate = merge(parse("nxos", patch), parse("nxos", source))
    rows = candidate[ROOT]["routing"]["bgp"]["neighbor"][0]["neighbor-afi-safi"]
    assert rows[0]["config"] == {
        "activate": True,
        "route-map-in": "INBOUND",
        "route-map-out": "REVISED",
    }
    assert rows[1]["config"] == {"activate": True, "route-map-out": "OUTBOUND"}
    assert parse("nxos", translate("nxos", candidate)) == candidate


def test_profile_cannot_change_during_merge_even_if_activation_has_no_policy():
    raw = (
        "router bgp 64512\n neighbor 192.0.2.5\n  remote-as 64513\n  address-family ipv4 unicast\n"
    )
    with pytest.raises(ConfigError):
        merge(parse("nxos", raw), parse("iosxr", raw))
