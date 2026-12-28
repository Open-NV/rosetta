"""IOS XR EVPN EVI, bridge-VNI and Ethernet segment projection tests."""

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.xr_evpn import Projection, render, validate

CASES = [
    """evpn
 evi 300
  bgp
   route-target import 64512:300
   route-target export 64512:300
  advertise-mac
l2vpn
 bridge group LAB-EVPN
  bridge-domain BD-300
   evi 300
""",
    """evpn
 interface Bundle-Ether10
  ethernet-segment
   identifier type 0 02.00.00.00.00.00.00.00.10
   load-balancing-mode single-active
   bgp route-target 4000.0000.0001
""",
    """evpn
 evi 400
  bgp
   route-target import 64512:400
   route-target export 64512:400
l2vpn
 bridge group LAB-OVERLAY
  bridge-domain BD-400
   evi 400
   member vni 10400
""",
    """interface Loopback0
 ipv4 address 192.0.2.1/32
interface TenGigE0/0/0/12.100 l2transport
 encapsulation dot1q 100
interface nve 1
 member vni 50100 mcast-group 239.1.1.1
 overlay-encapsulation vxlan
 source-interface Loopback0
l2vpn
 bridge group LAB-BG
  bridge-domain LAB-BD
   interface TenGigE0/0/0/12.100
   member vni 50100
""",
]


def project(native):
    projection = Projection("iosxr")
    for statement in inspect("iosxr", native).statements:
        projection.consume(statement)
    return projection.data()


def test_source_examples_project_and_round_trip():
    for case in CASES:
        data = project(case)
        validate(data)
        assert project(render("iosxr", data)) == data


def test_evi_targets_and_advertise_mac_are_scoped_to_evi():
    data = project(CASES[0])
    assert data["evi"] == [
        {
            "id": 300,
            "bgp": True,
            "route-target-import": ["64512:300"],
            "route-target-export": ["64512:300"],
            "advertise-mac": True,
        }
    ]


def test_l2vpn_evi_and_member_vni_are_bridge_domain_scoped():
    data = project(CASES[2])
    assert data["bridge-association"] == [
        {"group": "LAB-OVERLAY", "bridge-domain": "BD-400", "evi": 400, "member-vni": 10400}
    ]


def test_vxlan_nve_and_vni_only_bridge_association_round_trip():
    data = project(CASES[3])
    assert data["nve-interface"] == [
        {
            "name": "nve 1",
            "member-vni": [{"id": 50100, "multicast-group": "239.1.1.1"}],
            "overlay-encapsulation": "vxlan",
            "source-interface": "Loopback0",
        }
    ]
    assert data["bridge-association"] == [
        {"group": "LAB-BG", "bridge-domain": "LAB-BD", "member-vni": 50100}
    ]
    assert project(render("iosxr", data)) == data


def test_esi_uses_documented_type_zero_and_rt_forms():
    data = project(CASES[1])
    assert data["ethernet-segment"] == [
        {
            "interface": "Bundle-Ether10",
            "identifier": "02.00.00.00.00.00.00.00.10",
            "load-balancing-mode": "single-active",
            "bgp-route-target": "4000.0000.0001",
        }
    ]


@pytest.mark.parametrize(
    "native",
    [
        CASES[0].replace("evi 300", "evi 0", 1),
        CASES[0].replace("evi 300", "evi 65535", 1),
        CASES[0].replace("64512:300", "bad"),
        CASES[0].replace("route-target export 64512:300", "route-target import 64512:300"),
        CASES[1].replace("identifier type 0", "identifier type 1"),
        CASES[1].replace("02.00.00.00.00.00.00.00.10", "00.00.00.00.00.00.00.00.00"),
        CASES[1].replace("4000.0000.0001", "4000.0000"),
        CASES[1].replace("single-active", "port-active"),
        CASES[2].replace("member vni 10400", "member vni 16777216"),
        CASES[3].replace("239.1.1.1", "192.0.2.1"),
        CASES[3].replace("239.1.1.1", "224.0.0.1"),
        CASES[3].replace("source-interface Loopback0\n", "source-interface TenGigE0/0/0/1\n"),
        CASES[3].replace("member vni 50100\n", "member vni 50100\n member vni 50100\n", 1),
        CASES[3].replace("interface nve 1", "interface nve 0"),
        CASES[3].replace("overlay-encapsulation vxlan\n", "overlay-encapsulation gre\n"),
        CASES[3].replace(" member vni 50100 mcast-group 239.1.1.1\n", "", 1),
    ],
)
def test_invalid_native_rejected(native):
    with pytest.raises(ConfigError):
        project(native)


def test_duplicate_evi_and_segment_headers_rejected():
    with pytest.raises(ConfigError):
        project(CASES[0].replace(" evi 300\n", " evi 300\n evi 300\n", 1))
    with pytest.raises(ConfigError):
        project(
            CASES[1].replace(
                " interface Bundle-Ether10\n",
                " interface Bundle-Ether10\n interface Bundle-Ether10\n",
                1,
            )
        )


def test_duplicate_nve_header_and_vni_only_bridge_without_nve_rejected():
    with pytest.raises(ConfigError):
        project(CASES[3].replace("interface nve 1\n", "interface nve 1\ninterface nve 1\n", 1))
    with pytest.raises(ConfigError):
        project("l2vpn\n bridge group LAB\n  bridge-domain BD\n   member vni 50100\n")


def test_bgp_af_commands_and_unrelated_l2vpn_are_not_consumed():
    projection = Projection("iosxr")
    statements = inspect(
        "iosxr",
        "router bgp 64512\n address-family l2vpn evpn\n  neighbor 192.0.2.1\n"
        "l2vpn\n bridge group LAB\n  bridge-domain BD\n   flooding disable\n",
    ).statements
    assert all(projection.consume(statement) is False for statement in statements)


def test_bare_evpn_root_cannot_disappear():
    projection = Projection("iosxr")
    statements = inspect("iosxr", "evpn\n").statements
    assert len(statements) == 1
    assert projection.consume(statements[0]) is True
    with pytest.raises(ConfigError):
        projection.data()
