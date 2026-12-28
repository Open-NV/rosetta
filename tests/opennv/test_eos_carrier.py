"""Cross-feature controls for Ethernet attachments, named endpoints and VPLS."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate

PORT = "ip routing\ninterface Ethernet3\n no switchport\n"
ENDPOINT = """mpls ldp
 pseudowires
  pseudowire LAB
   neighbor 192.0.2.1
   pseudowire-id 430
   mtu 1600
"""
PATCH = """patch panel
 patch HANDOFF
  connector 1 interface Ethernet3 dot1q vlan 430
  connector 2 pseudowire ldp LAB
"""
PORT_PATCH = PATCH.replace(" dot1q vlan 430", "")
PEER = """router bgp 64512
 neighbor 192.0.2.3 remote-as 64513
 address-family vpls
  neighbor 192.0.2.3 activate
"""


def test_complete_attachments_and_stored_cli_aliases():
    native = PORT + ENDPOINT + PATCH + PEER
    short = (
        native.replace("pseudowires", "pseudowire")
        .replace("connector 1 interface Ethernet", "connector interface ethernet")
        .replace("connector 2 pseudowire", "connector pseudowire")
    )
    tree = parse("eos", short)
    assert tree == parse("eos", native)
    rendered = translate("eos", tree)
    assert "pseudowires" in rendered and "connector 1 interface Ethernet3" in rendered
    result = check_device("eos", short, readback=native)
    assert not result.candidate.unresolved and result.comparison == "equivalent-model"
    assert "eos-vpls-peering-and-service-review-required" in result.candidate.issues
    assert "eos-patch-endpoint-mtu-and-ldp-review-required" in result.candidate.issues
    for foreign in ["ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "sonic", "vyos"]:
        with pytest.raises(ConfigError):
            translate(foreign, tree)


@pytest.mark.parametrize(
    "native,missing",
    [
        (PATCH, {"eos-patch-routed-port-1", "eos-patch-ip-routing", "eos-patch-pseudowire"}),
        (PORT + PATCH, {"eos-patch-pseudowire"}),
        (
            PORT + ENDPOINT.replace("   pseudowire-id 430\n", "") + PATCH,
            {"eos-patch-pseudowire", "eos-pseudowire-endpoint"},
        ),
        (PEER.replace(" neighbor 192.0.2.3 remote-as 64513\n", ""), {"eos-vpls-peer"}),
    ],
)
def test_missing_local_definitions(native, missing):
    result = check_device("eos", native).candidate
    assert result.round_trip
    assert {item.code for item in result.unresolved} == missing


@pytest.mark.parametrize(
    "native",
    [
        PORT.replace("no switchport", "switchport") + PATCH,
        PORT + " ip address 192.0.2.5/30\n" + PORT_PATCH,
        PORT + "interface Ethernet3.9\n encapsulation dot1q vlan 430\n" + PATCH,
        PORT + "interface Ethernet3.9\n encapsulation dot1q vlan 320\n" + PORT_PATCH,
        PATCH.replace("connector 2", "connector 1"),
        PATCH.replace("vlan 430", "vlan 4095"),
        PATCH.replace("  connector 2 pseudowire ldp LAB\n", ""),
        PATCH
        + " patch SECOND\n  connector A interface Ethernet3\n  connector B interface Ethernet4\n",
        PATCH
        + " patch SECOND\n  connector A interface Ethernet4\n  connector B pseudowire ldp LAB\n",
        ENDPOINT + "  pseudowire CLONE\n   neighbor 192.0.2.1\n   pseudowire-id 430\n",
        ENDPOINT.replace("192.0.2.1", "224.0.0.1"),
        ENDPOINT.replace("430", "4294967296"),
        PEER + "  neighbor 192.0.2.3 activate\n",
    ],
)
def test_conflicting_endpoint_is_rejected(native):
    with pytest.raises(ConfigError):
        parse("eos", native)


def test_patch_validation_in_direct_models():
    model = parse("eos", PORT + ENDPOINT + PATCH)
    del model[ROOT]["mpls"]["eos-patch"][0]["patch-connector"]
    with pytest.raises(ConfigError):
        validate(model)


def test_other_ports_can_affect_tags():
    native = PORT + ENDPOINT + PATCH
    issue = "eos-patch-switch-wide-tag-interaction-review-required"
    assert issue not in check_device("eos", native).candidate.issues
    extra = """vlan 301
interface Ethernet7
 switchport mode dot1q-tunnel
 switchport access vlan 301
"""
    report = check_device("eos", native + extra).candidate
    assert issue in report.issues and report.round_trip and not report.unresolved
