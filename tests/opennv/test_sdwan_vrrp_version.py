import pytest

from opennv_rosetta import ConfigError, parse, parse_sdwan_session, render_sdwan_session

BODY = """interface GigabitEthernet1
 ip address 192.0.2.97 255.255.255.248
 vrrp 42 address-family ipv4
  address 192.0.2.100 primary
  priority 120
  vrrpv2
"""
SESSION = "config-transaction\n" + BODY + "commit\nend\n"


def gateway(model):
    return model["opennv-rosetta:device"]["interfaces"]["interface"][0]["config"]["gateway-group"][
        0
    ]


def test_sdwan_vrrpv2_is_explicit_and_keeps_transaction_boundary():
    session = parse_sdwan_session(SESSION)
    assert session.stages[0].committed is True
    assert session.ended is True
    row = gateway(session.stages[0].candidate)
    assert row == {
        "protocol": "vrrp",
        "group-id": 42,
        "family": "ipv4",
        "profile": "iosxe_sdwan",
        "address-family-mode": True,
        "ipv4-address": "192.0.2.100",
        "priority": 120,
        "vrrp-v2-compatibility": True,
    }
    rendered = render_sdwan_session(session)
    assert (
        "vrrp 42 address-family ipv4\n  vrrpv2\n  priority 120\n  address 192.0.2.100 primary"
        in rendered
    )
    assert rendered.rstrip().endswith("commit\nend")
    assert parse_sdwan_session(rendered) == session


def test_sdwan_vrrp_default_does_not_infer_v2():
    model = parse(
        "iosxe_sdwan",
        "interface GigabitEthernet1\n ip address 192.0.2.97 255.255.255.248\n"
        " vrrp 42 address-family ipv4\n  address 192.0.2.100 primary\n  priority 120\n",
    )
    assert "vrrp-v2-compatibility" not in gateway(model)


@pytest.mark.parametrize(
    "native",
    [
        "vrrp 42 address-family ipv4\n vrrpv2\n",
        "interface GigabitEthernet1\n vrrp 42 address-family ipv6\n  vrrpv2\n",
        "interface GigabitEthernet1\n ip address 192.0.2.97 255.255.255.248\n"
        " vrrp 42 address-family ipv4\n  vrrpv2\n  no vrrpv2\n",
    ],
)
def test_sdwan_vrrpv2_rejects_invalid_context_or_conflicting_setting(native):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)
