"""Cisco IOS XR Ethernet VPWS and VPLS service projection and cross-checks."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.references import check_references

RESEARCH = {
    row["id"]: row["native"]
    for row in json.loads((Path(__file__).parents[2] / "fixtures/research/iosxr.json").read_text())
    if row["id"].startswith("iosxr-l2vpn-")
}
VPWS = RESEARCH["iosxr-l2vpn-pseudowire-xconnect"]
BACKUP = RESEARCH["iosxr-l2vpn-xconnect-backup-pseudowire"]
VFI = RESEARCH["iosxr-l2vpn-bridge-domain-access-vfi"]

COMPLETE = """interface TenGigE0/0/0/1.140 l2transport
 encapsulation dot1q 140
 rewrite ingress tag pop 1 symmetric
interface TenGigE0/0/0/2.240 l2transport
 encapsulation dot1q 240
 rewrite ingress tag pop 1 symmetric
l2vpn
 pw-class LAB-PW
  encapsulation mpls
   protocol ldp
 xconnect group LAB-VPWS
  p2p WIRE
   interface TenGigE0/0/0/1.140
   neighbor ipv4 192.0.2.11 pw-id 140
    pw-class LAB-PW
    backup neighbor 192.0.2.12 pw-id 141
 bridge group LAB-MESH
  bridge-domain BD-240
   interface TenGigE0/0/0/2.240
    split-horizon group
   neighbor 192.0.2.21 pw-id 240
    split-horizon group
    pw-class LAB-PW
   vfi VFI-240
    neighbor 192.0.2.22 pw-id 240
     pw-class LAB-PW
    neighbor 192.0.2.23 pw-id 240
"""


@pytest.mark.parametrize("native", [VPWS, BACKUP, VFI])
def test_documented_research_cases_round_trip(native):
    config = parse("iosxr", native)
    assert parse("iosxr", translate("iosxr", config)) == config
    assert merge(config, config) == config
    with pytest.raises(ConfigError):
        translate("iosxe", config)


def test_legacy_vpws_shape_and_backup_peer_are_preserved():
    service = parse("iosxr", VPWS)[ROOT]["xr-services"]["ethernet-service"][0]
    assert service == {
        "kind": "pseudowire",
        "group": "LAB-VPWS",
        "name": "CIRCUIT-101",
        "interface": "TenGigE0/0/0/3.101",
        "neighbor": "192.0.2.2",
        "pw-id": 101,
    }
    standby = parse("iosxr", BACKUP)[ROOT]["xr-services"]["ethernet-service"][0]["backup"]
    assert standby == {"neighbor": "192.0.2.3", "pw-id": 102}


def test_closed_world_references_and_vfi_shape():
    config = parse("iosxr", VFI)
    service = config[ROOT]["xr-services"]
    assert service["ethernet-service"][0]["kind"] == "bridge"
    assert service["vpls-vfi"] == [
        {
            "group": "LAB-BRIDGE",
            "bridge-domain": "BD-220",
            "name": "VFI-220",
            "vpls-pw": [{"neighbor": "192.0.2.2", "pw-id": 220, "pw-class": "LAB-PW"}],
        }
    ]
    unresolved = {(issue.code, issue.item) for issue in check_references(config)}
    assert unresolved == {
        ("xr-l2vpn-attachment-interface", 1),
        ("xr-vpls-vfi-pw-class", 1),
    }


def test_vpws_and_vpls_share_class_without_conflating_peers():
    config = parse("iosxr", COMPLETE)
    service = config[ROOT]["xr-services"]
    assert service["xr-pw-class"] == [
        {"name": "LAB-PW", "encapsulation": "mpls", "protocol": "ldp"}
    ]
    bridge, wire = service["ethernet-service"]
    assert bridge["split-horizon"] is True
    assert wire["neighbor-ipv4"] is True
    assert wire["backup"] == {"neighbor": "192.0.2.12", "pw-id": 141}
    access = service["vpls-access-pw"][0]
    assert access["neighbor"] == "192.0.2.21"
    assert access["split-horizon"] is True
    assert [peer["neighbor"] for peer in service["vpls-vfi"][0]["vpls-pw"]] == [
        "192.0.2.22",
        "192.0.2.23",
    ]
    assert check_references(config) == ()
    native = translate("iosxr", config)
    assert parse("iosxr", native) == config
    result = check_device("iosxr", COMPLETE, readback=native)
    assert result.candidate.round_trip
    assert result.comparison == "equivalent-model"
    assert {
        "xr-l2vpn-mpls-transport-and-pw-encapsulation-review-required",
        "xr-l2vpn-pseudowire-failover-review-required",
        "xr-vpls-split-horizon-and-peer-mesh-review-required",
    } <= set(result.candidate.issues)


def test_vfi_shutdown_remains_scoped_to_its_instance():
    config = parse("iosxr", COMPLETE.replace("   vfi VFI-240\n", "   vfi VFI-240\n    shutdown\n"))
    row = config[ROOT]["xr-services"]["vpls-vfi"][0]
    assert row["shutdown"] is True
    native = translate("iosxr", config)
    assert parse("iosxr", native) == config
    assert (
        "xr-vpls-vfi-shutdown-service-impact-review-required"
        in check_device("iosxr", native).candidate.issues
    )


def test_vfi_and_evpn_bridges_coexist_without_cross_projection_consumption():
    native = (
        COMPLETE
        + """evpn
 evi 300
  bgp
   route-target import 64512:300
   route-target export 64512:300
l2vpn
 bridge group LAB-EVPN
  bridge-domain BD-300
   evi 300
"""
    )
    config = parse("iosxr", native)
    device = config[ROOT]
    assert device["xr-evpn"]["bridge-association"] == [
        {"group": "LAB-EVPN", "bridge-domain": "BD-300", "evi": 300}
    ]
    assert len(device["xr-services"]["vpls-vfi"]) == 1
    assert parse("iosxr", translate("iosxr", config)) == config


def test_multiple_circuits_and_bridge_domains_are_scoped():
    native = """l2vpn
 xconnect group LAB-WIRES
  p2p VC-1
   interface TenGigE0/0/0/0.10
   neighbor 192.0.2.1 pw-id 10
  p2p VC-2
   interface TenGigE0/0/0/0.20
   neighbor 192.0.2.1 pw-id 20
 bridge group LAB-PLANS
  bridge-domain BD-1
   vfi VFI-1
    neighbor 192.0.2.2 pw-id 10
  bridge-domain BD-2
   vfi VFI-2
    neighbor 192.0.2.2 pw-id 20
"""
    config = parse("iosxr", native)
    service = config[ROOT]["xr-services"]
    assert [row["name"] for row in service["ethernet-service"]] == ["VC-1", "VC-2"]
    assert [row["name"] for row in service["vpls-vfi"]] == ["VFI-1", "VFI-2"]
    assert parse("iosxr", translate("iosxr", config)) == config


def test_documented_implicit_vfi_split_horizon_rejects_manual_command():
    native = RESEARCH["iosxr-l2vpn-vfi-split-horizon"]
    with pytest.raises(ConfigError):
        parse("iosxr", native)


@pytest.mark.parametrize(
    "native",
    [
        BACKUP.replace("backup neighbor 192.0.2.3", "backup neighbor 192.0.2.2"),
        BACKUP.replace("backup neighbor 192.0.2.3 pw-id 102", "backup neighbor 192.0.2.3 pw-id 0"),
        BACKUP.replace("    backup neighbor", "   backup neighbor"),
        BACKUP.replace("192.0.2.3", "ff02::1"),
        VPWS.replace("TenGigE0/0/0/3.101", "Serial0/0/0/3.101"),
        VFI.replace("     pw-class LAB-PW", "     backup neighbor 192.0.2.3 pw-id 222"),
        VFI.replace("     pw-class LAB-PW", "     pw-class LAB-PW\n     pw-class OTHER"),
        COMPLETE.replace("   protocol ldp", "   protocol l2tpv3"),
        COMPLETE.replace("  encapsulation mpls", "  encapsulation l2tpv3"),
        COMPLETE.replace("    neighbor 192.0.2.22", "    neighbor 192.0.2.21"),
        COMPLETE.replace("    neighbor 192.0.2.23", "    neighbor 192.0.2.22"),
        COMPLETE.replace("    neighbor 192.0.2.23 pw-id 240", "    neighbor 192.0.2.12 pw-id 141"),
        COMPLETE.replace(
            "    neighbor 192.0.2.23 pw-id 240", "    neighbor 192.0.2.23 pw-id 4294967296"
        ),
        COMPLETE.replace("    neighbor 192.0.2.23", "    neighbor 169.254.1.2"),
        COMPLETE.replace("   vfi VFI-240", "   vfi VFI-240\n   vfi VFI-241"),
        COMPLETE + "  bridge-domain BD-241\n   vfi VFI-240\n    neighbor 192.0.2.99 pw-id 243\n",
        "l2vpn\n bridge group LAB\n  bridge-domain BD\n   vfi EMPTY\n",
        "l2vpn\n pw-class EMPTY\n",
    ],
)
def test_bad_pseudowire_scope_and_endpoint_rejected(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


def test_invalid_direct_model_rejected_without_rendering():
    config = parse("iosxr", COMPLETE)
    vfi = config[ROOT]["xr-services"]["vpls-vfi"][0]
    altered = deepcopy(config)
    altered[ROOT]["xr-services"]["vpls-vfi"][0]["vpls-pw"][0]["split-horizon"] = True
    with pytest.raises(ConfigError):
        validate(altered)
    altered = deepcopy(config)
    altered[ROOT]["xr-services"]["vpls-vfi"].append(deepcopy(vfi))
    with pytest.raises(ConfigError):
        validate(altered)
    backup = next(
        row
        for row in config[ROOT]["xr-services"]["ethernet-service"]
        if row["kind"] == "pseudowire"
    )
    backup["backup"]["pw-id"] = 0
    with pytest.raises(ConfigError):
        validate(config)


def test_routed_interface_cannot_be_used_as_attachment():
    native = "interface TenGigE0/0/0/3.101\n ipv4 address 192.0.2.1/32\n" + VPWS
    with pytest.raises(ConfigError):
        parse("iosxr", native)
