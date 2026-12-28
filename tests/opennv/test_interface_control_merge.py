"""Atomic safety and command placement when combining Ethernet controls."""

import pytest

from opennv_rosetta import ConfigError, merge, parse, translate


@pytest.mark.parametrize(
    "original,change",
    [
        ("speed 100", "speed 1000"),
        ("ip verify unicast source reachable-via rx", "ip verify unicast source reachable-via any"),
        ("storm-control broadcast level 1.00", "storm-control broadcast level 2.00"),
        (
            "switchport mode access\n switchport port-security\n switchport port-security maximum 2",
            "switchport mode access\n switchport port-security\n switchport port-security maximum 5",
        ),
    ],
)
def test_interface_protection_changes_require_review(original, change):
    prefix = "interface GigabitEthernet1/0/10\n "
    running = parse("iosxe", prefix + original)
    assert merge(running, running) == running
    with pytest.raises(ConfigError, match="Review replacement of interface controls"):
        merge(parse("iosxe", prefix + change), running)


def test_routed_interface_order_for_forwarding_controls():
    text = """interface GigabitEthernet1
 no switchport
 ip address 192.0.2.0 255.255.255.254
 ip verify unicast source reachable-via rx
 mpls ip
 no shutdown
"""
    rendered = translate("iosxe", parse("iosxe", text))
    for feature in ("ip verify unicast", "mpls ip"):
        assert (
            rendered.index("no switchport")
            < rendered.index("ip address")
            < rendered.index(feature)
            < rendered.index("no shutdown")
        )
