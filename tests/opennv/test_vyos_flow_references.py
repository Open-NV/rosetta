"""A reachable-looking collector name cannot establish local VRF membership."""

import pytest

from opennv_rosetta import check_device


@pytest.mark.parametrize(
    "selector,issue",
    [
        ("source-interface eth1", "flow-collector-source-vrf"),
        ("source-address 192.0.2.11", "flow-collector-local-address"),
    ],
)
def test_vrf_is_resolved_separately_from_local_source(selector, issue):
    native = f"""set interfaces ethernet eth0 description INPUT
set interfaces ethernet eth1 address 192.0.2.11/24
set system flow-accounting netflow interface eth0
set system flow-accounting netflow server 192.0.2.240 {selector}
"""
    assert not check_device("vyos", native).candidate.unresolved
    scoped = native + "set system flow-accounting vrf mgmt\n"
    for extra in ("", "set interfaces ethernet eth1 vrf BLUE\n"):
        problems = check_device(
            "vyos", scoped + extra, implicit_vrfs=("mgmt", "BLUE")
        ).candidate.unresolved
        assert [p.code for p in problems] == [issue]
    matching = scoped + "set interfaces ethernet eth1 vrf mgmt\n"
    assert not check_device("vyos", matching, implicit_vrfs=("mgmt",)).candidate.unresolved


def test_ipv6_source_is_the_configured_host_and_not_an_entire_subnet():
    native = """set interfaces ethernet eth0 address 2001:db8::11/64
set system flow-accounting netflow interface eth0
set system flow-accounting netflow server 2001:db8:100::24 source-address 2001:db8::11
"""
    assert not check_device("vyos", native).candidate.unresolved
    foreign = native.replace("source-address 2001:db8::11", "source-address 2001:db8::12")
    assert [i.code for i in check_device("vyos", foreign).candidate.unresolved] == [
        "flow-collector-local-address"
    ]
