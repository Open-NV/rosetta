import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.render import normalized

MODERN = """vrf definition BLUE
 rd 65000:10
 address-family ipv4
 exit-address-family
 address-family ipv6
 exit-address-family
!
interface GigabitEthernet1/1
 vrf forwarding BLUE
 ip address 192.0.2.1 255.255.255.0
 ipv6 address 2001:db8:1::1/64
!"""

LEGACY = """ip vrf BLUE
 rd 65000:10
!
interface GigabitEthernet1/1
 ip vrf forwarding BLUE
 ip address 192.0.2.1 255.255.255.0
!"""


def test_modern_vrf_definition_and_forwarding_roundtrip():
    model = parse("ios", MODERN)
    vrf = model[ROOT]["network-instances"]["network-instance"][0]["config"]
    assert vrf["ios-vrf-definition"] is True
    assert vrf["address-family"] == ["ipv4", "ipv6"]
    rendered = translate("ios", model)
    assert (
        "vrf definition BLUE\n rd 65000:10\n address-family ipv4\n exit-address-family\n address-family ipv6\n exit-address-family\n!"
        in rendered
    )
    assert " vrf forwarding BLUE\n" in rendered
    assert " ip vrf forwarding BLUE\n" not in rendered
    assert normalized(parse("ios", rendered)) == normalized(model)


def test_legacy_ip_vrf_syntax_remains_unchanged():
    model = parse("ios", LEGACY)
    rendered = translate("ios", model)
    assert "ip vrf BLUE\n rd 65000:10\n!" in rendered
    assert " ip vrf forwarding BLUE\n" in rendered
    assert normalized(parse("ios", rendered)) == normalized(model)


@pytest.mark.parametrize(
    "native",
    [
        "vrf definition BLUE\n address-family ipv4\n address-family ipv4",
        "vrf definition BLUE\n exit-address-family",
        "ip vrf BLUE\n address-family ipv4",
        "ip vrf BLUE\nvrf definition BLUE",
        "vrf definition BLUE\nip vrf BLUE",
        "vrf definition BLUE\nvrf definition BLUE",
        "vrf definition BLUE\n mdt default 239.10.1.1",
        "vrf definition BLUE\n route-target both 65000:1",
    ],
)
def test_invalid_or_legacy_address_family_is_rejected(native):
    with pytest.raises(ConfigError):
        parse("ios", native)


def test_modern_ios_vrf_cannot_be_rendered_as_another_profile():
    with pytest.raises(ConfigError):
        translate("iosxe", parse("ios", MODERN))
