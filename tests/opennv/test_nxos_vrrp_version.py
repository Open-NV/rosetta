import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate

NATIVE = """interface Ethernet1/1
 no switchport
 ip address 192.0.2.97/29
 vrrp 42
  address 192.0.2.100
  priority 120
  no shutdown
"""


def group(model):
    return model[ROOT]["interfaces"]["interface"][0]["config"]["gateway-group"][0]


def test_nxos_classic_ipv4_vrrp_is_v2_and_round_trips():
    model = parse("nxos", NATIVE)
    row = group(model)
    assert row == {
        "protocol": "vrrp",
        "group-id": 42,
        "family": "ipv4",
        "profile": "nxos",
        "ipv4-address": "192.0.2.100",
        "priority": 120,
        "enabled": True,
    }
    rendered = translate("nxos", model)
    assert " vrrp 42\n  priority 120\n  address 192.0.2.100\n  no shutdown" in rendered
    assert "vrrpv3" not in rendered
    assert parse("nxos", rendered) == model


@pytest.mark.parametrize(
    "body",
    [
        "vrrp 0\n  address 192.0.2.100\n  no shutdown",
        "vrrp 256\n  address 192.0.2.100\n  no shutdown",
        "vrrp 42\n  ip 192.0.2.100\n  no shutdown",
        "vrrp 42\n  address 192.0.2.104\n  no shutdown",
        "vrrp 42\n  address 2001:db8::100\n  no shutdown",
    ],
)
def test_nxos_classic_vrrp_rejects_invalid_or_incomplete_group(body):
    with pytest.raises(ConfigError):
        parse(
            "nxos",
            "interface Ethernet1/1\n no switchport\n ip address 192.0.2.97/29\n "
            + body.replace("\n", "\n "),
        )


def test_nxos_classic_vrrp_remains_distinct_from_vrrpv3():
    model = parse(
        "nxos",
        "feature vrrpv3\ninterface Ethernet1/1\n no switchport\n ip address 192.0.2.97/29\n"
        " vrrpv3 42 address-family ipv4\n  address 192.0.2.100 primary\n",
    )
    row = group(model)
    assert row["address-family-mode"] is True
    assert "enabled" not in row
    rendered = translate("nxos", model)
    assert "vrrpv3 42 address-family ipv4" in rendered
    assert " vrrp 42\n" not in rendered


@pytest.mark.parametrize(
    "command, enabled", [("", None), ("shutdown", False), ("no shutdown", True)]
)
def test_group_administrative_state_is_preserved(command, enabled):
    model = parse("nxos", "feature vrrp\n" + NATIVE.replace("no shutdown", command))
    assert group(model).get("enabled") is enabled
    assert parse("nxos", translate("nxos", model)) == model


def test_no_conflicting_activations():
    with pytest.raises(ConfigError):
        parse("nxos", "feature vrrp\nfeature vrrpv3\n" + NATIVE)


@pytest.mark.parametrize(
    "other",
    [
        "feature vrrpv3\n",
        "interface Ethernet1/2\n no switchport\n ip address 198.51.100.2/24\n"
        " vrrpv3 43 address-family ipv4\n  address 198.51.100.1 primary\n",
    ],
)
def test_one_device_wide_nexus_vrrp_mode(other):
    with pytest.raises(ConfigError, match="Conflicting NX-OS VRRP features"):
        parse("nxos", other + NATIVE)
