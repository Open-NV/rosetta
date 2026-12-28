"""Nexus 7000 Ethernet VPWS and VPLS typed configuration."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.references import check_references

FIXTURES = Path(__file__).parents[2] / "fixtures"


def fixture(path, name):
    return next(
        row["native"] for row in json.loads((FIXTURES / path).read_text()) if row["id"] == name
    )


RESEARCH = fixture("research/nxos.json", "nxos-l2vpn-vpws-access-circuit")
HARDWARE = fixture("hardware/nxos.json", "nxos-n7k-vpls-static-pseudowire")

FEATURES = """feature-set mpls
feature mpls ldp
feature mpls l2vpn
l2vpn feature evc
"""
VPWS = (
    FEATURES
    + """interface ethernet 2/1.100
 encapsulation dot1q 220
interface pseudowire 12
 control-word include
 description LAB-PW
 mtu 1500
 neighbor 192.0.2.2 220
 encapsulation mpls
l2vpn xconnect context LAB-VPWS
 internetworking ethernet
 member Ethernet2/1.100 service-instance 220
 member pseudowire 12
"""
)
VPLS_VLAN = (
    FEATURES
    + """vlan 320
interface Ethernet2/4
 switchport mode trunk
 switchport trunk allowed vlan 320
l2vpn vfi context LAB-VPLS
 vpn id 320
 member 192.0.2.3 encapsulation mpls
 member 192.0.2.4 encapsulation mpls
vlan configuration 320
 member vfi LAB-VPLS
"""
)
VPLS_BRIDGE = (
    FEATURES
    + """system bridge-domain 250-260
interface Ethernet2/5
 no switchport
 service instance 15 ethernet
  encapsulation dot1q 250
  no shutdown
interface Ethernet2/6
 no switchport
 service instance 16 ethernet
  encapsulation dot1q 250
interface Pseudowire25
 neighbor 192.0.2.25 250
 encapsulation mpls
l2vpn vfi context LAB-VPLS
 vpn 250
 member Pseudowire25
bridge-domain 250
 member vfi LAB-VPLS
 member Ethernet2/5 service instance 15
 member ethernet 2/6 service instance 16
"""
)


@pytest.mark.parametrize("native", [RESEARCH, HARDWARE, VPWS, VPLS_VLAN, VPLS_BRIDGE])
def test_typed_round_trip_profile_and_merge(native):
    candidate = parse("nxos", native)
    assert parse("nxos", translate("nxos", candidate)) == candidate
    assert merge(candidate, candidate) == candidate
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)
    with pytest.raises(ConfigError):
        parse("iosxe", native)


def test_subinterface_reference_uses_wire_tag_not_subinterface_index():
    candidate = parse("nxos", RESEARCH)
    cfg = candidate[ROOT]
    assert cfg["interfaces"]["interface"][0]["config"]["dot1q"] == {"outer-id": 220}
    assert cfg["nxos-l2vpn"]["nx-l2vpn-xconnect"][0] == {
        "name": "rosetta-vpws",
        "internetworking": "ethernet",
        "attachment": {"interface": "Ethernet2/1.100", "service-instance": 220},
    }
    issues = {issue.code for issue in check_references(candidate)}
    assert "nx-l2vpn-attachment-interface" not in issues
    assert "nx-l2vpn-xconnect-pseudowire" in issues
    assert "nx-l2vpn-feature" in issues


def test_static_vfi_hardware_fragment_reports_missing_access_and_underlay():
    candidate = parse("nxos", HARDWARE)
    data = candidate[ROOT]["nxos-l2vpn"]
    assert data["nx-l2vpn-pw"][0]["vc-id"] == 100
    assert data["nx-l2vpn-vfi"][0]["pw-id"] == [12]
    issues = {issue.code for issue in check_references(candidate)}
    assert issues == {"nx-l2vpn-mpls-ldp", "nx-vpls-vfi-access-binding"}


def test_complete_vpws_resolves_local_ethernet_and_named_pseudowire():
    data = parse("nxos", VPWS)
    assert check_references(data) == ()
    cfg = data[ROOT]["nxos-l2vpn"]
    assert cfg["nx-l2vpn-pw"][0] == {
        "id": 12,
        "encapsulation": "mpls",
        "neighbor": "192.0.2.2",
        "vc-id": 220,
        "description": "LAB-PW",
        "control-word": "include",
        "mtu": 1500,
    }
    assert cfg["nx-l2vpn-xconnect"][0]["pw-id"] == 12
    check = check_device("nxos", VPWS, readback=translate("nxos", data))
    assert check.candidate.round_trip
    assert check.comparison == "equivalent-model"
    assert {
        "nxos-n7k-l2vpn-platform-line-card-license-review-required",
        "nxos-l2vpn-mpls-transport-and-pseudowire-peer-review-required",
    } <= set(check.candidate.issues)


def test_vlan_vfi_includes_direct_core_peers_and_vpn_id_alias():
    candidate = parse("nxos", VPLS_VLAN)
    assert check_references(candidate) == ()
    cfg = candidate[ROOT]["nxos-l2vpn"]
    assert cfg["nx-l2vpn-vfi"] == [
        {
            "name": "LAB-VPLS",
            "vpn-id": 320,
            "vpn-id-keyword": True,
            "peer": ["192.0.2.3", "192.0.2.4"],
        }
    ]
    assert cfg["nx-vpls-vlan"] == [{"vlan-id": 320, "vfi": "LAB-VPLS"}]
    native = translate("nxos", candidate)
    assert " vpn id 320" in native
    assert (
        "nxos-vpls-peer-mesh-and-split-horizon-review-required"
        in check_device("nxos", native).candidate.issues
    )


def test_efp_service_id_is_distinct_from_vlan_and_bridge_id():
    candidate = parse("nxos", VPLS_BRIDGE)
    assert check_references(candidate) == ()
    cfg = candidate[ROOT]["nxos-l2vpn"]
    assert cfg["bridge-domain-range"] == "250-260"
    assert cfg["nx-l2vpn-efp"][0] == {
        "interface": "Ethernet2/5",
        "service-instance": 15,
        "vlan-id": 250,
        "enabled": True,
    }
    assert cfg["nx-vpls-bridge-domain"][0]["nx-vpls-bridge-member"] == [
        {"interface": "Ethernet2/5", "service-instance": 15},
        {"interface": "Ethernet2/6", "service-instance": 16},
    ]
    assert (
        "nxos-n7k-efp-bridge-domain-capability-review-required"
        in check_device("nxos", VPLS_BRIDGE).candidate.issues
    )


def test_missing_access_pw_and_vfi_references_are_redacted():
    candidate = parse(
        "nxos",
        """l2vpn xconnect context UNRESOLVED
 member ethernet 2/2.100 service-instance 120
 member pseudowire 42
vlan configuration 121
 member vfi OTHER
""",
    )
    issues = {issue.code for issue in check_references(candidate)}
    assert {
        "nx-l2vpn-xconnect-pseudowire",
        "nx-l2vpn-attachment-interface",
        "nx-vpls-vlan",
        "nx-vpls-vlan-vfi",
    } <= issues


def test_multicast_snooping_and_vlan_vfi_share_vlan_configuration():
    native = VPLS_VLAN.replace(" member vfi LAB-VPLS", " ip igmp snooping\n member vfi LAB-VPLS")
    data = parse("nxos", native)
    assert data[ROOT]["multicast"]["snooping-vlan"][0]["vlan-id"] == 320
    assert data[ROOT]["nxos-l2vpn"]["nx-vpls-vlan"][0]["vfi"] == "LAB-VPLS"
    assert parse("nxos", translate("nxos", data)) == data


def test_vpls_bridge_members_missing_external_efp_are_reported():
    native = """bridge-domain 250
 member vfi EXTERNAL
 member ethernet 2/3 service instance 15
"""
    data = parse("nxos", native)
    issues = {issue.code for issue in check_references(data)}
    assert {
        "nx-vpls-bridge-vfi",
        "nx-vpls-bridge-reservation",
        "nx-vpls-bridge-attachment-interface",
        "nx-vpls-bridge-attachment-efp",
    } <= issues


@pytest.mark.parametrize(
    "native",
    [
        VPWS.replace("service-instance 220", "service-instance 221"),
        VPWS.replace("encapsulation dot1q 220", "encapsulation dot1q 968"),
        VPWS.replace("encapsulation dot1q 220", "encapsulation dot1q 1"),
        VPWS.replace(" encapsulation dot1q 220", " ip address 192.0.2.1/24"),
        VPWS.replace(
            " encapsulation dot1q 220", " encapsulation dot1q 220\n ip address 192.0.2.1/24"
        ),
        VPWS.replace("192.0.2.2", "224.0.0.1"),
        VPWS.replace("192.0.2.2", "127.1.1.1"),
        VPWS.replace("192.0.2.2", "169.254.1.2"),
        VPWS.replace("192.0.2.2", "2001:db8::1"),
        VPWS.replace("neighbor 192.0.2.2 220", "neighbor 192.0.2.2 4294967296"),
        VPWS.replace("pseudowire 12", "pseudowire 8193"),
        VPWS.replace("mtu 1500", "mtu 9217"),
        VPWS.replace("control-word include", "control-word ignore"),
        VPWS.replace("member Ethernet2/1.100", "member Serial2/1.100"),
        VPWS.replace("internetworking ethernet", "internetworking ip"),
        VPWS.replace(" member pseudowire 12", " member pseudowire 12\n member pseudowire 13"),
        VPWS.replace("member pseudowire 12", "member pseudowire 12 service-instance 1"),
        VPWS.replace("l2vpn xconnect context LAB-VPWS", "l2vpn xconnect context BAD;NAME"),
        VPWS + "l2vpn xconnect context DUP\n member ethernet 2/1.100 service-instance 220\n",
        VPWS + "l2vpn xconnect context DUP\n member pseudowire 12\n",
        VPWS + "interface pseudowire 13\n neighbor 192.0.2.2 220\n encapsulation mpls\n",
        VPWS + "interface ethernet 2/1.200\n encapsulation dot1q 220\n",
        VPLS_VLAN.replace("member 192.0.2.4", "member 192.0.2.3"),
        VPLS_VLAN.replace("vpn id 320", "vpn id 0"),
        VPLS_VLAN + "vlan configuration 321\n member vfi LAB-VPLS\n",
        VPLS_BRIDGE.replace("system bridge-domain 250-260", "system bridge-domain 255-260"),
        VPLS_BRIDGE.replace("system bridge-domain 250-260", "system bridge-domain 250-260,260"),
        VPLS_BRIDGE.replace("  encapsulation dot1q 250", "  encapsulation dot1q 251", 1),
        VPLS_BRIDGE.replace(" no switchport", " switchport mode trunk", 1),
        VPLS_BRIDGE
        + "interface Ethernet2/7\n switchport mode trunk\n switchport trunk allowed vlan 250\n",
        VPLS_BRIDGE + "vlan configuration 250\n member vfi OTHER\n",
        VPLS_BRIDGE + "l2vpn xconnect context DUP\n member ethernet 2/5 service-instance 15\n",
        VPLS_BRIDGE + "l2vpn vfi context DUP\n vpn 260\n member pseudowire 25\n",
        "l2vpn vfi context EMPTY\n vpn 1\n",
        "interface pseudowire 9\n encapsulation mpls\n",
        "interface pseudowire0\n",
        "interface pseudowireBAD\n",
        "l2vpn xconnect context EMPTY\n",
    ],
)
def test_invalid_services_and_conflicts_rejected(native):
    with pytest.raises(ConfigError):
        parse("nxos", native)


def test_direct_model_checks_conflicting_members_and_profile():
    candidate = parse("nxos", VPWS)
    altered = deepcopy(candidate)
    altered[ROOT]["nxos-l2vpn"]["profile"] = "iosxe"
    with pytest.raises(ConfigError):
        validate(altered)
    altered = deepcopy(candidate)
    row = deepcopy(altered[ROOT]["nxos-l2vpn"]["nx-l2vpn-xconnect"][0])
    row["name"] = "OTHER"
    altered[ROOT]["nxos-l2vpn"]["nx-l2vpn-xconnect"].append(row)
    with pytest.raises(ConfigError):
        validate(altered)
    altered = deepcopy(candidate)
    altered[ROOT]["nxos-l2vpn"]["nx-l2vpn-xconnect"][0]["attachment"]["service-instance"] = 100
    with pytest.raises(ConfigError):
        validate(altered)


def test_inline_pseudowire_and_hierarchical_evc_activation():
    native = """feature-set mpls
feature mpls ldp
feature mpls l2vpn
l2vpn
 feature evc
interface Ethernet2/1
 no shutdown
l2vpn xconnect context LAB-PORT
 member Ethernet2/1
 member pseudowire12 192.0.2.2 220 encapsulation mpls
"""
    candidate = parse("nxos", native)
    service = candidate[ROOT]["nxos-l2vpn"]
    assert service["evc-command"] == "l2vpn-context"
    assert service["nx-l2vpn-xconnect"][0]["inline-pw"] == {
        "neighbor": "192.0.2.2",
        "vc-id": 220,
    }
    assert check_references(candidate) == ()
    assert parse("nxos", translate("nxos", candidate)) == candidate
    with pytest.raises(ConfigError):
        parse(
            "nxos",
            native + "interface pseudowire 12\n neighbor 192.0.2.2 220\n encapsulation mpls\n",
        )
    with pytest.raises(ConfigError):
        parse(
            "nxos",
            native + "interface pseudowire 13\n neighbor 192.0.2.2 220\n encapsulation mpls\n",
        )


def test_named_pseudowires_in_one_vfi_require_same_mtu():
    native = VPLS_BRIDGE.replace(
        " member Pseudowire25", " member Pseudowire25\n member pseudowire 26"
    )
    native += "interface pseudowire 26\n neighbor 192.0.2.26 250\n mtu 9000\n encapsulation mpls\n"
    with pytest.raises(ConfigError):
        parse("nxos", native)
    candidate = parse("nxos", native.replace("mtu 9000", "mtu 1500"))
    assert check_references(candidate) == ()


def test_direct_model_cannot_claim_pseudowire_in_generic_interfaces():
    candidate = parse("nxos", VPWS)
    candidate[ROOT]["interfaces"]["interface"].append(
        {"name": "Pseudowire12", "config": {"name": "Pseudowire12"}}
    )
    with pytest.raises(ConfigError):
        validate(candidate)


@pytest.mark.parametrize(
    ("header", "actual"),
    [
        ("ethernet2/5", "ethernet2/5"),
        ("ETHERNET2/5", "ETHERNET2/5"),
        ("Ethernet2/5", "Ethernet2/5"),
        ("ethernet 2/5", "Ethernet2/5"),
    ],
)
def test_compact_efp_port_spelling_round_trips_without_duplicate_interfaces(header, actual):
    native = VPLS_BRIDGE.replace("interface Ethernet2/5", f"interface {header}")
    candidate = parse("nxos", native)
    assert candidate[ROOT]["interfaces"]["interface"][0]["name"] == actual
    assert candidate[ROOT]["nxos-l2vpn"]["nx-l2vpn-efp"][0]["interface"] == "Ethernet2/5"
    assert check_references(candidate) == ()

    rendered = translate("nxos", candidate)
    assert f"interface {actual}\n service instance 15 ethernet" in rendered
    assert parse("nxos", rendered) == candidate


def test_lowercase_port_with_multiple_efps_keeps_one_generic_interface():
    native = """interface ethernet2/1
 no switchport
 service instance 1 ethernet
  encapsulation dot1q 100
 service instance 2 ethernet
  encapsulation dot1q 101
"""
    candidate = parse("nxos", native)
    assert len(candidate[ROOT]["interfaces"]["interface"]) == 1
    assert len(candidate[ROOT]["nxos-l2vpn"]["nx-l2vpn-efp"]) == 2
    rendered = translate("nxos", candidate)
    assert "interface Ethernet2/1" not in rendered
    assert parse("nxos", rendered) == candidate
