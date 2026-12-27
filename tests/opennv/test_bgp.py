import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate

AF_PLATFORMS = ("ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos", "vyos")


@pytest.mark.parametrize("platform", AF_PLATFORMS)
@pytest.mark.parametrize("version", [4, 6])
def test_afi_safi_networks(platform, version):
    prefix = "192.0.2.0/24" if version == 4 else "2001:db8::/64"
    source = parse(
        "iosxr", f"router bgp 64512\n address-family ipv{version} unicast\n  network {prefix}"
    )
    assert parse(platform, translate(platform, source)) == source


@pytest.mark.parametrize(
    ("platform", "command"),
    [
        ("ios", "address-family ipv4\n  network 192.0.2.0"),
        ("eos", "address-family ipv4\n  network 2001:db8::/64"),
        ("eos", "address-family ipv6\n  network 192.0.2.0/24"),
        ("iosxe", "address-family ipv4\n  neighbor 192.0.2.2 activate"),
        ("nxos", "address-family ipv4 unicast\n  network 192.0.2.1/24"),
        ("iosxr", "address-family ipv6 unicast\n  network 2001:db8::/64 route-policy OUT"),
        ("ios", "address-family vpnv4"),
        ("iosxe_sdwan", "address-family ipv4 vrf 10"),
        ("eos", "address-family evpn"),
    ],
)
def test_bgp_must_not_guess_missing_context(platform, command):
    with pytest.raises(ConfigError):
        parse(platform, "router bgp 64512\n " + command)


def test_policy_and_activation_overlay():
    text = "router bgp 64512\n neighbor 192.0.2.1 remote-as 64513\n address-family ipv4\n  neighbor 192.0.2.1 "
    candidate = merge(parse("eos", text + "route-map LAB out"), parse("eos", text + "activate"))
    peer = candidate[ROOT]["routing"]["bgp"]["afi-safi"][0]["peer"][0]
    assert peer["config"] == {"activate": True, "route-map-out": "LAB"}
    assert parse("ios", translate("ios", candidate)) == candidate
    for platform in ("vyos", "iosxr", "sonic"):
        with pytest.raises(ConfigError):
            translate(platform, candidate)
