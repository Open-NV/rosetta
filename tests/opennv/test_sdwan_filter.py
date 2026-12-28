"""Implicit transport filters are scoped to each cEdge tunnel."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate

EDGE = "iosxe_sdwan"
PREFIX = "sdwan\n interface GigabitEthernet2\n  tunnel-interface\n   "


@pytest.mark.parametrize(
    "service", "bfd bgp dhcp dns https icmp netconf ntp ospf snmp sshd stun all".split()
)
@pytest.mark.parametrize("allow", [True, False])
def test_explicit_service(service, allow):
    line = ("" if allow else "no ") + "allow-service " + service
    text = PREFIX + line
    model = parse(EDGE, text)
    tunnel = model[ROOT]["sd-wan"]["transport"][0]["tunnel"]
    assert tunnel["service"] == [{"name": service, "enabled": allow}]
    assert line in [s.strip() for s in translate(EDGE, model).splitlines()]
    result = check_device(EDGE, text, readback=text)
    expected = set()
    if allow and service in {"https", "netconf", "snmp", "sshd", "all"}:
        expected.add("sdwan-transport-management-access-review-required")
    if allow and service in {"ntp", "all"}:
        expected.add("sdwan-transport-ntp-server-review-required")
    if not allow and service in {"ntp", "stun", "dhcp", "dns"}:
        expected.add("sdwan-transport-service-denial-release-review-required")
    assert result.candidate.round_trip and set(result.candidate.issues) == expected
    assert result.candidate == result.readback
    assert result.passed_offline_checks == (not expected)


@pytest.mark.parametrize("service", ["https", "snmp", "ospf", "bfd"])
def test_service_obeys_interface_and_preserves_negative(service):
    text = PREFIX + f"allow-service {service}\n   no allow-service sshd"
    other = f"\n !\n interface GigabitEthernet3\n  tunnel-interface\n   allow-service {service}"
    base = parse(EDGE, text + other)
    result = merge(parse(EDGE, PREFIX + "no allow-service " + service), base)
    ports = result[ROOT]["sd-wan"]["transport"]
    assert ports[0]["tunnel"]["service"] == [
        {"name": service, "enabled": False},
        {"name": "sshd", "enabled": False},
    ]
    assert ports[1]["tunnel"]["service"] == [{"name": service, "enabled": True}]
    assert parse(EDGE, translate(EDGE, result)) == result
    with pytest.raises(ConfigError):
        parse(EDGE, text + "\n   no allow-service " + service)
    with pytest.raises(ConfigError):
        parse(EDGE, text + "\n   allow-service all")
