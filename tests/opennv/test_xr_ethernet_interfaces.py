"""IOS XR bridge routing, Ethernet attachment and bundle extension regressions."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    check_device,
    parse,
    parse_xr_session,
    render_xr_session,
    translate,
)
from opennv_rosetta.references import check_references

SAMPLES = {
    row["id"]: row["native"]
    for row in json.loads((Path(__file__).parents[2] / "fixtures/research/iosxr.json").read_text())
}
PORT = "TenGigE0/0/0/0"
EFP = f"interface {PORT}.200 l2transport\n encapsulation dot1q 100 exact\n rewrite ingress tag pop 1 symmetric\n"
BRIDGE = f"l2vpn\n bridge group CAMPUS\n  bridge-domain USERS\n   interface {PORT}.200\n"
BVI = "interface BVI900\n ipv4 address 192.0.2.1/24\n ipv4 address 198.51.100.1/24 secondary\n ipv6 address 2001:db8:100::1/64\n"
IRB = EFP + BRIDGE + "   routed interface BVI 900\n" + BVI
FDB = (
    BRIDGE
    + "    static-mac-address 0002.0000.0001\n   flooding unknown-unicast disable\n   mac\n    learning disable\n    aging\n     time 500\n    static-address 2.0.2 drop\n"
)


def round_trip(native):
    candidate = parse("iosxr", native)
    rendered = translate("iosxr", candidate)
    assert parse("iosxr", rendered) == candidate
    return candidate


def reference_codes(candidate):
    return {issue.code for issue in check_references(candidate)}


@pytest.mark.parametrize(
    "key", ["iosxr-loopback-interface", "iosxr-bundle-ether", "iosxr-bundle-member"]
)
def test_existing_iosxr_session_fixtures(key):
    session = parse_xr_session(SAMPLES[key])
    assert parse_xr_session(render_xr_session(session)) == session
    assert session.boundary == "commit\n"
    expected = {"xr-bundle-parent"} if key == "iosxr-bundle-member" else set()
    assert reference_codes(session.candidate) == expected


def test_loopback_number_and_l3_address_variations():
    candidate = round_trip(
        "interface loopback 0\n description Router-ID\n ipv4 address 192.0.2.1/32\n"
        " ipv4 address 198.51.100.1/32 secondary\n ipv6 address 2001:db8::1/128\n"
    )
    assert candidate[ROOT]["interfaces"]["interface"][0]["name"] == "Loopback0"
    assert "ipv6 address 2001:db8::1/128" in translate("iosxr", candidate)


def test_existing_irb_fragment_has_typed_routed_binding_and_missing_attachment():
    candidate = round_trip(SAMPLES["iosxr-bvi-irb-bridge-domain"])
    assert candidate[ROOT]["xr-services"]["xr-bridge-settings"] == [
        {"group": "LAB-BG", "bridge-domain": "LAB-BD", "routed-interface": "BVI100"}
    ]
    assert reference_codes(candidate) == {"xr-l2vpn-attachment-interface"}


def test_integrated_routed_bridge_exact_tag_and_address_ownership():
    candidate = round_trip(IRB)
    assert not reference_codes(candidate)
    assert candidate[ROOT]["xr-services"]["xr-bridge-settings"][0]["routed-interface"] == "BVI900"
    physical = next(
        row for row in candidate[ROOT]["interfaces"]["interface"] if row["name"].endswith(".200")
    )
    assert physical["config"]["xr-efp"] == {
        "match": "dot1q",
        "outer-id": 100,
        "exact": True,
        "pop": 1,
    }
    assert (
        "xr-irb-bvi-attachment-tag-rewrite-and-forwarding-review-required"
        in check_device("iosxr", IRB).candidate.issues
    )
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)


def test_full_physical_and_bundle_irb():
    native = (
        "interface tengige 0/0/0/0 l2transport\n description ACCESS\n"
        + BRIDGE.replace(PORT + ".200", PORT)
        + "   routed interface BVI4294967295\ninterface BVI4294967295\n ipv4 address 192.0.2.1/24\n"
    )
    assert not reference_codes(round_trip(native))
    native = (
        "interface Bundle-Ether25 l2transport\n bundle minimum-active links 1\n"
        f"interface {PORT}\n bundle id 25 mode active\n"
        + BRIDGE.replace(PORT + ".200", "Bundle-Ether25")
        + "   routed interface BVI900\n"
        + BVI
    )
    assert not reference_codes(round_trip(native))


def test_partial_routed_bridge_and_bvi_dependencies():
    native = "l2vpn\n bridge group A\n  bridge-domain B\n   routed interface BVI22\n"
    assert reference_codes(round_trip(native)) == {
        "xr-irb-routed-interface",
        "xr-irb-bridge-attachment",
    }
    assert reference_codes(round_trip(native + "interface BVI22\n description Gateway\n")) == {
        "xr-irb-bvi-address",
        "xr-irb-bridge-attachment",
    }


def test_bridge_fdb_domain_settings_and_attachment_static_mac():
    candidate = round_trip(EFP + FDB)
    service = candidate[ROOT]["xr-services"]
    assert service["ethernet-service"][0]["static-mac-address"] == ["0002.0000.0001"]
    assert service["xr-bridge-settings"] == [
        {
            "group": "CAMPUS",
            "bridge-domain": "USERS",
            "mac-learning-disabled": True,
            "mac-aging-time": 500,
            "flooding": "unknown-unicast-disable",
            "static-mac-drop": ["0002.0000.0002"],
        }
    ]
    assert not reference_codes(candidate)
    assert (
        "xr-bridge-fdb-and-forwarding-review-required"
        in check_device("iosxr", EFP + FDB).candidate.issues
    )
    with pytest.raises(ConfigError):
        translate("nxos", candidate)


def test_full_port_fdb_and_storm_coexist_with_stable_attachment_projection():
    native = (
        f"interface {PORT} l2transport\n"
        + BRIDGE.replace(PORT + ".200", PORT)
        + "    static-mac-address 0002.0000.0001\n    storm-control broadcast kbps 1000\n"
    )
    candidate = round_trip(native)
    assert "xr-storm" in candidate[ROOT]
    assert "xr-services" in candidate[ROOT]
    with pytest.raises(ConfigError):
        parse(
            "iosxr",
            native
            + f"  bridge-domain ANOTHER\n   interface {PORT}\n    storm-control broadcast kbps 1000\n",
        )


def test_static_mac_on_vfi_and_access_pseudowire():
    candidate = round_trip(
        EFP
        + BRIDGE
        + "   vfi VFI\n    neighbor 192.0.2.2 pw-id 100\n     static-mac-address 0002.0000.0003\n   neighbor 192.0.2.3 pw-id 101\n    static-mac-address 0002.0000.0004\n"
    )
    data = candidate[ROOT]["xr-services"]
    assert data["vpls-vfi"][0]["vpls-pw"][0]["static-mac-address"] == ["0002.0000.0003"]
    assert data["vpls-access-pw"][0]["static-mac-address"] == ["0002.0000.0004"]
    assert not reference_codes(candidate)


@pytest.mark.parametrize(
    "native",
    [
        SAMPLES["iosxr-bridge-domain-mac-learning"],
        IRB.replace("BVI900", "BVI0"),
        IRB.replace("BVI 900", "BVI 4294967296"),
        IRB.replace("BVI 900", "Loopback0"),
        IRB + "l2vpn\n bridge group CAMPUS\n  bridge-domain OTHER\n   routed interface BVI900\n",
        IRB.replace(
            "   routed interface BVI 900\n",
            "   routed interface BVI900\n   routed interface BVI901\n",
        ),
        IRB.replace("100 exact", "100-200 exact"),
        EFP + BRIDGE.replace(PORT + ".200", PORT) + f"interface {PORT} l2transport\n",
        BRIDGE.replace(PORT + ".200", PORT) + f"interface {PORT}\n ipv4 address 192.0.2.10/24\n",
        EFP + FDB.replace("0002.0000.0001", "0100.0000.0001"),
        EFP + FDB.replace("0002.0000.0001", "0000.0000.0000"),
        EFP + FDB.replace("2.0.2 drop", "2.0.1 drop"),
        EFP + FDB.replace("time 500", "time 299"),
        EFP + FDB.replace("time 500", "time 30001"),
        EFP + BRIDGE + "   mac\n",
        EFP + BRIDGE + "   mac\n    learning disable\n    aging\n",
        EFP + BRIDGE + "   flooding disable\n   flooding unknown-unicast disable\n",
        EFP + BRIDGE + "   mac\n    learning disable\n    learning disable\n",
        "interface BVI0\n ipv4 address 192.0.2.1/24\n",
    ],
)
def test_unsupported_or_conflicting_bridge_configuration(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


def test_bundle_bandwidth_wait_while_and_lacp_member_controls():
    native = (
        "interface Bundle-Ether 16\n bundle minimum-active links 1\n"
        " bundle minimum-active bandwidth 10000000\n bundle wait-while 1000\n"
        f"interface {PORT}\n bundle id 16 mode active\n bundle port-priority 5000\n lacp period short\n"
        "interface TenGigE0/0/0/1\n bundle id 16 mode passive\n"
    )
    candidate = round_trip(native)
    assert not reference_codes(candidate)
    rows = {row["name"]: row["config"] for row in candidate[ROOT]["interfaces"]["interface"]}
    assert rows[PORT]["iosxr-bundle-member"] == {
        "profile": "iosxr",
        "port-priority": 5000,
        "lacp-period-short": True,
    }
    assert rows["Bundle-Ether16"]["iosxr-bundle"]["minimum-active-bandwidth"] == 10000000
    assert rows["Bundle-Ether16"]["iosxr-bundle"]["wait-while"] == 1000
    assert "iosxr-bundle-hardware-review-required" in check_device("iosxr", native).candidate.issues
    assert round_trip(SAMPLES["iosxr-evpn-multihoming-bundle-lacp"])
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)


def test_static_bundle_mode_and_partial_member_controls():
    candidate = round_trip(f"interface {PORT}\n bundle id 20\n")
    assert candidate[ROOT]["interfaces"]["interface"][0]["config"]["channel-group"] == {
        "id": 20,
        "mode": "on",
    }
    assert reference_codes(candidate) == {"xr-bundle-parent"}
    assert reference_codes(round_trip(f"interface {PORT}\n bundle port-priority 65535\n")) == {
        "xr-bundle-lacp-membership"
    }


@pytest.mark.parametrize(
    "native",
    [
        "interface Bundle-Ether20\n bundle minimum-active bandwidth 0\n",
        "interface Bundle-Ether20\n bundle minimum-active bandwidth 80000001\n",
        "interface Bundle-Ether20\n bundle wait-while 2001\n",
        f"interface {PORT}\n bundle port-priority 0\n",
        f"interface {PORT}\n bundle port-priority 65536\n",
        f"interface {PORT}\n bundle id 20\n lacp period short\n",
        f"interface {PORT}\n bundle id 20 mode active\n ipv4 address 192.0.2.1/30\n",
        f"interface {PORT}.10\n bundle id 20 mode active\n",
        f"interface {PORT}\n bundle id 20 mode active\ninterface {PORT}.10 l2transport\n encapsulation dot1q 10\n",
        "interface Loopback20\n bundle id 20 mode active\n",
        "interface Bundle-Ether65536\n description Invalid\n",
        f"interface {PORT}\n bundle id 65536 mode active\n",
    ],
)
def test_invalid_bundle_members_or_settings(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)
