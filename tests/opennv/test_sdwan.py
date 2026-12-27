import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, merge, parse, translate

EDGE = "iosxe_sdwan"
HEAD = "sdwan\n interface GigabitEthernet1\n  tunnel-interface\n   "


@pytest.mark.parametrize(
    "config",
    [
        "system\n vbond 192.0.2.1 local",
        "system\n vbond 192.0.2.256",
        "system\n vbond invalid..lab",
        "system\n vbond -edge.lab",
        "sdwan\n interface GigabitEthernet1\n  tloc-extension GigabitEthernet1",
        "sdwan\n interface GigabitEthernet1\n  tloc-extension GigabitEthernet2\n  tunnel-interface",
        "sdwan\n omp\n  address-family ipv6\n   advertise made-up",
        "sdwan\n omp\n  address-family ipv4\n   advertise bgp\n   no advertise bgp",
        "sdwan\n omp\n  graceful-restart\n  no graceful-restart",
        "sdwan\n omp\n  address-family ipv4 vrf 5\n   advertise connected",
        "policy\n control-policy P\n  default-action accept",
        "apply-policy\n site-list LAB control-policy P out",
        "vpn 0\n interface ge0/0",
        HEAD + "bind GigabitEthernet1",
        HEAD + "color mpls\n   restrict",
        HEAD + "color blue\n   color green",
        HEAD + "allow-service all\n   no allow-service sshd",
        HEAD + "allow-service dhcp\n   no allow-service dhcp",
        HEAD + "allow-service unknown",
        HEAD + "color unknown",
    ],
)
def test_reject_ambiguous_or_nonedge_commands(config):
    with pytest.raises(ConfigError):
        parse(EDGE, config)


@pytest.mark.parametrize("platform", [p for p in PLATFORMS if p != EDGE])
def test_ensure_controller_managed_transport_is_never_translated_to_autonomous_platform(platform):
    command = HEAD + "color mpls restrict"
    with pytest.raises(ConfigError):
        parse(platform, command)
    with pytest.raises(ConfigError):
        translate(platform, parse(EDGE, command))


def test_preserve_explicit_service_disablement_and_independent_families():
    config = (
        HEAD
        + "color mpls restrict\n   allow-service dhcp\n   allow-service icmp\n !\n omp\n  address-family ipv4\n   advertise static"
    )
    update = HEAD + "no allow-service icmp\n !\n omp\n  address-family ipv6\n   advertise connected"
    candidate = merge(parse(EDGE, update), parse(EDGE, config))
    details = candidate[ROOT]["sd-wan"]
    assert details["transport"][0]["tunnel"]["service"] == [
        {"name": "dhcp", "enabled": True},
        {"name": "icmp", "enabled": False},
    ]
    assert len(details["omp"]["omp-family"]) == 2
    rendered = translate(EDGE, candidate)
    assert "no allow-service icmp" in rendered
    assert parse(EDGE, rendered) == candidate
