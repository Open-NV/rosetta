import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.model import ROOT

SAMPLE = """interface GigabitEthernet0/0/0/1
 ipv4 address 192.0.2.97/29
router vrrp
 interface GigabitEthernet0/0/0/1
  address-family ipv4
   vrrp 42 version 2
    address 192.0.2.100
    priority 120
"""


def _gateway(text):
    return parse("iosxr", text)[ROOT]["routing"]["xr-gateway"][0]


def test_explicit_ipv4_vrrp_v2_round_trip():
    expected = {
        "protocol": "vrrp",
        "interface": "GigabitEthernet0/0/0/1",
        "family": "ipv4",
        "group-id": 42,
        "version": 2,
        "address": "192.0.2.100",
        "priority": 120,
    }
    model = parse("iosxr", SAMPLE)
    assert _gateway(SAMPLE) == expected
    rendered = translate("iosxr", model)
    assert "address-family ipv4\n   vrrp 42 version 2" in rendered
    assert parse("iosxr", rendered) == model


@pytest.mark.parametrize("group", ["vrrp 42", "vrrp 42 version 3"])
def test_implicit_and_explicit_v3_remain_distinct(group):
    source = SAMPLE.replace("vrrp 42 version 2", group)
    gateway = _gateway(source)
    if group.endswith("version 3"):
        assert gateway["version"] == 3
    else:
        assert "version" not in gateway
    assert _gateway(translate("iosxr", parse("iosxr", source))) == gateway


@pytest.mark.parametrize(
    "replacement",
    ["vrrp 42 version 1", "vrrp 0 version 2", "vrrp 256 version 2"],
)
def test_rejects_unsupported_vrrp_version_or_group(replacement):
    with pytest.raises(ConfigError):
        parse("iosxr", SAMPLE.replace("vrrp 42 version 2", replacement))


def test_rejects_explicit_version_on_ipv6():
    source = SAMPLE.replace("ipv4 address 192.0.2.97/29", "ipv6 address 2001:db8::1/64")
    source = source.replace("address-family ipv4", "address-family ipv6")
    with pytest.raises(ConfigError):
        parse("iosxr", source)
