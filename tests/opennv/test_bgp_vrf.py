import pytest

from opennv_rosetta import ConfigError, merge, parse, translate, validate
from opennv_rosetta.references import check_references


def vrf_families(candidate):
    return candidate["opennv-rosetta:device"]["routing"]["bgp"]["vrf-afi-safi"]


def test_cedge_vrf_neighbors_are_separate_from_global_neighbors_and_omp_is_scoped():
    native = (
        "router bgp 64520\n"
        " neighbor 192.0.2.2 remote-as 64521\n"
        " address-family ipv4 unicast vrf 10\n"
        "  network 198.51.100.0 mask 255.255.255.0\n"
        "  neighbor 192.0.2.2 remote-as 64522\n"
        "  redistribute omp route-map OMP-TO-BGP\n"
        " exit-address-family\n"
    )
    candidate = parse("iosxe_sdwan", native)
    bgp = candidate["opennv-rosetta:device"]["routing"]["bgp"]
    assert bgp["neighbor"] == [{"address": "192.0.2.2", "config": {"remote-as": 64521}}]
    row = vrf_families(candidate)[0]
    assert row["profile"] == "iosxe_sdwan"
    assert row["vrf"] == "10"
    assert row["neighbor"] == [{"address": "192.0.2.2", "config": {"remote-as": 64522}}]
    assert row["redistribute-omp"] is True
    assert row["redistribute-omp-route-map"] == "OMP-TO-BGP"
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", candidate)) == candidate


def test_cedge_service_vrf_connected_static_and_omp_redistribution_round_trip():
    native = (
        "router bgp 64520\n"
        " address-family ipv4 unicast vrf 10\n"
        "  redistribute connected route-map CONNECTED-TO-BGP\n"
        "  redistribute omp route-map OMP-TO-BGP\n"
        "  redistribute static route-map STATIC-TO-BGP\n"
        " exit-address-family\n"
        "route-map CONNECTED-TO-BGP permit 10\n"
        "route-map OMP-TO-BGP permit 10\n"
        "route-map STATIC-TO-BGP permit 10\n"
    )
    candidate = parse("iosxe_sdwan", native)
    row = vrf_families(candidate)[0]
    assert row["redistribute-connected"] is True
    assert row["redistribute-connected-route-map"] == "CONNECTED-TO-BGP"
    assert row["redistribute-omp"] is True
    assert row["redistribute-omp-route-map"] == "OMP-TO-BGP"
    assert row["redistribute-static"] is True
    assert row["redistribute-static-route-map"] == "STATIC-TO-BGP"
    assert not check_references(candidate, implicit_vrfs=("10",))
    rendered = translate("iosxe_sdwan", candidate)
    assert "redistribute connected route-map CONNECTED-TO-BGP" in rendered
    assert "redistribute static route-map STATIC-TO-BGP" in rendered
    assert parse("iosxe_sdwan", rendered) == candidate


@pytest.mark.parametrize(
    "command",
    [
        "redistribute connected",
        "redistribute connected route-map CONNECTED",
        "redistribute static",
        "redistribute static route-map STATIC",
    ],
)
def test_cedge_service_vrf_rejects_duplicate_local_redistribution(command):
    native = (
        "router bgp 64520\n address-family ipv4 unicast vrf 10\n  "
        + command
        + "\n  "
        + command
        + "\n"
    )
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)


@pytest.mark.parametrize(
    "profile,af",
    [
        ("ios", "ipv4 vrf CUST"),
        ("iosxe", "ipv4 vrf CUST"),
        ("iosxe_sdwan", "ipv6 unicast vrf 10"),
    ],
)
@pytest.mark.parametrize("source", ["connected", "static"])
def test_local_redistribution_is_limited_to_cedge_ipv4_service_vrf(profile, af, source):
    with pytest.raises(ConfigError):
        parse(profile, f"router bgp 64520\n address-family {af}\n  redistribute {source}\n")


def test_local_redistribution_route_map_reference_is_checked():
    candidate = parse(
        "iosxe_sdwan",
        "router bgp 64520\n address-family ipv4 unicast vrf 10\n"
        "  redistribute connected route-map NOT-DEFINED\n",
    )
    assert [issue.code for issue in check_references(candidate, implicit_vrfs=("10",))] == [
        "bgp-route-map"
    ]


@pytest.mark.parametrize("source", ["connected", "static"])
def test_local_redistribution_rejects_false_model_values(source):
    candidate = parse(
        "iosxe_sdwan",
        f"router bgp 64520\n address-family ipv4 unicast vrf 10\n  redistribute {source}\n",
    )
    vrf_families(candidate)[0][f"redistribute-{source}"] = False
    with pytest.raises(ConfigError):
        validate(candidate)
    with pytest.raises(ConfigError, match="explicitly enabled"):
        translate("iosxe_sdwan", candidate)


def test_local_redistribution_route_map_requires_enabled_source():
    candidate = parse(
        "iosxe_sdwan",
        "router bgp 64520\n address-family ipv4 unicast vrf 10\n"
        "  redistribute connected route-map CONNECTED\n",
    )
    del vrf_families(candidate)[0]["redistribute-connected"]
    with pytest.raises(ConfigError):
        validate(candidate)


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_autonomous_vrf_address_family_round_trip(platform):
    native = (
        "router bgp 64512\n"
        " address-family ipv4 vrf CUST-A\n"
        "  network 203.0.113.0 mask 255.255.255.0\n"
        "  neighbor 203.0.113.2 remote-as 64513\n"
        " exit-address-family\n"
    )
    candidate = parse(platform, native)
    row = vrf_families(candidate)[0]
    assert row["profile"] == platform
    assert row["vrf"] == "CUST-A"
    assert parse(platform, translate(platform, candidate)) == candidate


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_autonomous_profile_rejects_omp_redistribution(platform):
    native = "router bgp 64512\n address-family ipv4 vrf CUST-A\n  redistribute omp\n"
    with pytest.raises(ConfigError):
        parse(platform, native)


@pytest.mark.parametrize("address_family", ["ipv6 unicast vrf 10", "ipv4 unicast vrf 512"])
def test_cedge_rejects_unsupported_omp_scope(address_family):
    native = f"router bgp 64520\n address-family {address_family}\n  redistribute omp\n"
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)


@pytest.mark.parametrize("vpn", ["0", "512", "65531", "CUST"])
def test_cedge_vrf_requires_service_vpn_number(vpn):
    native = (
        f"router bgp 64520\n address-family ipv4 unicast vrf {vpn}\n"
        " network 198.51.100.0 mask 255.255.255.0\n"
    )
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)


@pytest.mark.parametrize("vpn", ["1", "511", "513", "65530"])
def test_cedge_accepts_service_vpn_boundaries(vpn):
    native = (
        f"router bgp 64520\n address-family ipv4 unicast vrf {vpn}\n"
        "  network 198.51.100.0 mask 255.255.255.0\n"
    )
    candidate = parse("iosxe_sdwan", native)
    assert vrf_families(candidate)[0]["vrf"] == vpn


def test_cedge_vrf_address_family_cannot_be_flattened_to_autonomous_xe():
    candidate = parse(
        "iosxe_sdwan",
        "router bgp 64520\n address-family ipv4 unicast vrf 10\n  redistribute omp\n",
    )
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)


def test_global_cedge_omp_redistribution_remains_in_global_address_family():
    native = "router bgp 64520\n address-family ipv4\n  redistribute omp\n exit-address-family\n"
    candidate = parse("iosxe_sdwan", native)
    row = candidate["opennv-rosetta:device"]["routing"]["bgp"]["afi-safi"][0]
    assert row["profile"] == "iosxe_sdwan"
    assert row["redistribute-omp"] is True
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", candidate)) == candidate


@pytest.mark.parametrize("platform", ["ios", "iosxe", "iosxe_sdwan"])
def test_distinct_vrf_policy_on_reused_peer(platform):
    native = """router bgp 64512
 address-family ipv4 vrf 11
  neighbor 192.0.2.2 route-map SITE11-IMPORT in
  neighbor 192.0.2.2 remote-as 64513
  neighbor 192.0.2.2 activate
  neighbor 192.0.2.2 send-community both
 exit-address-family
 address-family ipv4 vrf 12
  neighbor 192.0.2.2 remote-as 64514
  neighbor 192.0.2.2 route-map SITE12-EXPORT out
  neighbor 192.0.2.2 next-hop-self
 exit-address-family
"""
    model = parse(platform, native)
    rows = vrf_families(model)
    assert [(row["vrf"], row["neighbor"][0]["config"]) for row in rows] == [
        (
            "11",
            {
                "remote-as": 64513,
                "route-map-in": "SITE11-IMPORT",
                "activate": True,
                "send-community": "both",
            },
        ),
        ("12", {"remote-as": 64514, "route-map-out": "SITE12-EXPORT", "next-hop-self": True}),
    ]
    assert parse(platform, translate(platform, model)) == model


def test_global_neighbor_cannot_complete_a_missing_vrf_remote_as():
    with pytest.raises(ConfigError):
        parse(
            "iosxe",
            "router bgp 64512\n neighbor 192.0.2.2 remote-as 64513\n address-family ipv4 vrf GREEN\n  neighbor 192.0.2.2 activate\n",
        )


@pytest.mark.parametrize("profile", ["ios", "iosxe", "iosxe_sdwan"])
def test_vrf_peer_overlay_is_scoped_by_vrf_and_family(profile):
    first = """router bgp 64512
 address-family ipv4 vrf 10
  neighbor 192.0.2.2 remote-as 64513
  neighbor 192.0.2.2 route-map IMPORT in
 exit-address-family
 address-family ipv4 vrf 20
  neighbor 192.0.2.2 remote-as 64514
 exit-address-family
 address-family ipv6 vrf 10
  network 2001:db8::/48
 exit-address-family
"""
    second = """router bgp 64512
 address-family ipv4 vrf 10
  neighbor 192.0.2.2 remote-as 64513
  neighbor 192.0.2.2 route-map EXPORT out
 exit-address-family
"""
    running = parse(profile, first)
    updated = merge(parse(profile, second), running)
    before = {(row["vrf"], row["name"]): row for row in vrf_families(running)}
    after = {(row["vrf"], row["name"]): row for row in vrf_families(updated)}
    assert before.keys() == after.keys()
    assert after["10", "ipv4-unicast"]["neighbor"][0]["config"] == {
        "remote-as": 64513,
        "route-map-in": "IMPORT",
        "route-map-out": "EXPORT",
    }
    for key in [("20", "ipv4-unicast"), ("10", "ipv6-unicast")]:
        assert before[key] == after[key]
    assert parse(profile, translate(profile, updated)) == updated
