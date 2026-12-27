import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate


@pytest.mark.parametrize(
    "rd",
    [
        "1:4294967296",
        "65536:65536",
        "192.0.2.1:65536",
        "4294967296:0",
        "a:1",
        "1:2:3",
        "192.0.2.300:1",
        "1:-2",
        "1:01",
    ],
)
def test_route_distinguisher_width(rd):
    with pytest.raises(ConfigError):
        parse("iosxe", "vrf definition Blue\n rd " + rd)


def test_instances_do_not_collide_on_matching_route_keys():
    command = "ip route vrf {} 198.51.100.0 255.255.255.0 Null0"
    left = parse("iosxe", command.format("Red"))
    right = parse("iosxe", command.format("Blue"))
    result = merge(right, left)
    assert len(result[ROOT]["routing"]["vrf-static-route"]) == 2
    assert parse("iosxe", translate("iosxe", result)) == result
    with pytest.raises(ConfigError):
        translate("eos", result)


def test_declaration_scope():
    doc = parse("nxos", "vrf context Lab\n rd 64512:99")
    assert translate("iosxe", doc) == "vrf definition Lab\n rd 64512:99\n!\n"
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", doc)
    with pytest.raises(ConfigError):
        parse("vyos", "set vrf name blue table 1001\nset vrf name red table 1001")


@pytest.mark.parametrize(
    "command",
    [
        "vrf definition BLUE\n exit-address-family",
        "vrf definition BLUE\n address-family ipv4\n address-family ipv4",
        "ip route vrf LAB 192.0.2.1 255.255.255.0 Null0",
        "ip route vrf LAB 192.0.2.0 255.255.255.0 2001:db8::1",
        "ipv6 route vrf LAB 2001:db8::/64 192.0.2.1",
    ],
)
def test_invalid_scoped_commands(command):
    with pytest.raises(ConfigError):
        parse("iosxe", command)
