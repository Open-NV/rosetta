import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate


@pytest.mark.parametrize(
    "platform,native",
    [
        (
            "eos",
            "ip route vrf VrfRED 192.0.2.0/24 198.51.100.1\nipv6 route vrf VrfRED 2001:db8:1::/64 2001:db8::1",
        ),
        (
            "nxos",
            "vrf context VrfRED\n ip route 192.0.2.0/24 198.51.100.1\n ipv6 route 2001:db8:1::/64 2001:db8::1",
        ),
        (
            "iosxr",
            "router static\n vrf VrfRED\n  address-family ipv4 unicast\n   192.0.2.0/24 198.51.100.1\n  address-family ipv6 unicast\n   2001:db8:1::/64 2001:db8::1",
        ),
    ],
)
def test_named_vrf_static_routes_round_trip(platform, native):
    candidate = parse(platform, native)
    assert candidate[ROOT]["routing"]["vrf-static-route"] == [
        {"vrf": "VrfRED", "prefix": "192.0.2.0/24", "next-hop": "198.51.100.1"},
        {"vrf": "VrfRED", "prefix": "2001:db8:1::/64", "next-hop": "2001:db8::1"},
    ]
    rendered = translate(platform, candidate)
    assert parse(platform, rendered) == candidate


def test_xr_mixed_global_and_named_vrf_routes_keep_scopes():
    native = (
        "router static\n address-family ipv4 unicast\n  203.0.113.0/24 192.0.2.1\n"
        " vrf VrfRED\n  address-family ipv6 unicast\n   2001:db8:1::/64 2001:db8::1"
    )
    candidate = parse("iosxr", native)
    rendered = translate("iosxr", candidate)
    assert " address-family ipv4 unicast\n  203.0.113.0/24 192.0.2.1" in rendered
    assert " vrf VrfRED\n  address-family ipv6 unicast\n   2001:db8:1::/64 2001:db8::1" in rendered
    assert parse("iosxr", rendered) == candidate


@pytest.mark.parametrize(
    "platform,native",
    [
        ("eos", "ip route vrf R 2001:db8::/64 192.0.2.1"),
        ("eos", "ipv6 route vrf R 192.0.2.0/24 2001:db8::1"),
        ("nxos", "vrf context R\n ip route 2001:db8::/64 192.0.2.1"),
        (
            "iosxr",
            "router static\n vrf R\n  address-family ipv4 unicast\n   2001:db8::/64 2001:db8::1",
        ),
        ("nxos", "vrf context VrfRED\n ip route 192.0.2.0/24 198.51.100.1 tag 100"),
    ],
)
def test_invalid_native_route_is_rejected(platform, native):
    with pytest.raises(ConfigError):
        parse(platform, native)


@pytest.mark.parametrize("platform", ["eos", "nxos", "iosxr"])
def test_two_named_tables_share_prefix_and_one_has_two_next_hops(platform):
    source = parse(
        "eos",
        """vrf instance R
!
vrf instance S
!
ip route vrf R 203.0.113.0/24 192.0.2.2
ip route vrf R 203.0.113.0/24 192.0.2.3
ip route vrf S 203.0.113.0/24 192.0.2.2
ip route 203.0.113.0/24 198.51.100.2
""",
    )
    rendered = translate(platform, source)
    assert parse(platform, rendered) == source
    if platform == "iosxr":
        assert rendered.count("router static\n") == 1
        assert rendered.count("address-family ipv4 unicast\n") == 3
        assert rendered.count(" vrf R\n") == 1
    if platform == "nxos":
        assert rendered.count("vrf context R\n") == 1


@pytest.mark.parametrize("platform", ["eos", "nxos", "iosxr"])
def test_named_discard_and_route_tracking_cannot_be_dropped(platform):
    for path in ("Null0", "192.0.2.1 track 20"):
        source = parse(
            "iosxe", f"vrf definition R\n!\nip route vrf R 203.0.113.0 255.255.255.0 {path}\n"
        )
        with pytest.raises(ConfigError):
            translate(platform, source)
