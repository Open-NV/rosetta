"""Offline controls for MACsec endpoint mapping and clear-frame policy review."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, check_device, merge, parse, translate
from opennv_rosetta.macsec_pair import check_macsec_pair
from opennv_rosetta.references import check_references

CASES = {
    item["id"]: item["native"]
    for item in json.loads(
        (Path(__file__).resolve().parents[2] / "fixtures/macsec-variants/variants.json").read_text()
    )
}
XE = CASES["macsec-iosxe-wan-eapol-enable"]
NX = CASES["macsec-nxos-eapol-ethernet"]
XR = """macsec-policy SECURE
 cipher-suite GCM-AES-256
 key-server-priority 96
 conf-offset CONF-OFFSET-0
 security-policy must-secure
 window-size 64
!
interface HundredGigE0/0/0/1
 macsec psk-keychain LOCAL-XR policy SECURE
 no shutdown
!
"""
PORT = "interface GigabitEthernet0/0/1\n "
NEXUS = "interface Ethernet1/1\n "


@pytest.mark.parametrize("os,raw", [("iosxe", XE), ("nxos", NX)])
def test_port_mapping_matches_privately_provisioned_endpoints_only_on_its_own_os(os, raw):
    data = parse(os, raw)
    cfg = data[ROOT]["interfaces"]["interface"][0]["config"]["macsec-transport"]
    assert cfg["profile"] == os and cfg["eapol-ethertype"] == 0x888F
    assert cfg["eapol-destination"] == "0180.c200.0004"
    assert not check_references(data)
    assert parse(os, translate(os, data)) == data
    assert (
        "macsec-eapol-transport-and-peer-review-required" in check_device(os, raw).candidate.issues
    )
    for target in set(PLATFORMS) - {os}:
        with pytest.raises(ConfigError):
            translate(target, data)


@pytest.mark.parametrize(
    "target",
    ["bridge-group-address", "broadcast-address", "lldp-multicast-address", "02AB.CDEF.0001"],
)
def test_xe_destination_on_child_is_distinct_from_clear_tag_on_parent(target):
    raw = (
        PORT
        + "macsec dot1q-in-clear 1\n!\ninterface GigabitEthernet0/0/1.7\n encapsulation dot1q 410\n eapol destination-address "
        + target
    )
    model = parse("iosxe", raw)
    parent, child = [
        row["config"]["macsec-transport"] for row in model[ROOT]["interfaces"]["interface"]
    ]
    assert parent == {"profile": "iosxe", "dot1q-in-clear": 1}
    assert child == {"profile": "iosxe", "eapol-destination": target.lower()}
    assert parse("iosxe", translate("iosxe", model)) == model


def test_xe_two_subinterfaces_keep_independent_key_references_without_inventing_policies():
    raw = CASES["macsec-iosxe-wan-two-tags"]
    model = parse("iosxe", raw)
    assert not check_references(model)
    parent, a, b = [row["config"] for row in model[ROOT]["interfaces"]["interface"]]
    assert parent["macsec-transport"]["dot1q-in-clear"] == 1
    for child, key, tag in ((a, "WEST", 410), (b, "EAST", 411)):
        assert child["macsec"] == {"key-chain": key}
        assert child["macsec-transport"]["wan-enabled"] is True
        assert child["dot1q"]["outer-id"] == tag
    rendered = translate("iosxe", model)
    assert "mka policy" not in rendered
    assert rendered.index("key-chain WEST") < rendered.index("\n macsec\n")
    assert not check_macsec_pair("iosxe", raw, "iosxe", XE).passed_pair_checks


@pytest.mark.parametrize("value", ["0x600", "0x0600", "0x888E", "0xFFFF"])
def test_nexus_alternate_ethertype_round_trip(value):
    raw = NEXUS + "eapol mac-address 0180.c200.00FF ethertype " + value
    model = parse("nxos", raw)
    assert model[ROOT]["interfaces"]["interface"][0]["config"]["macsec-transport"][
        "eapol-ethertype"
    ] == int(value, 16)
    assert parse("nxos", translate("nxos", model)) == model


def test_omitted_type_stays_omitted_and_replacement_cannot_inherit_previous_value():
    address = NEXUS + "eapol mac-address broadcast-address"
    model = parse("nxos", address)
    assert "ethertype" not in translate("nxos", model)
    with pytest.raises(ConfigError):
        merge(model, parse("nxos", address + " ethertype 0x888f"))
    with pytest.raises(ConfigError):
        parse("nxos", address + " ethertype 0x888f\n eapol mac-address broadcast-address")


@pytest.mark.parametrize(
    "platform,raw",
    [
        ("nxos", NEXUS + "eapol mac-address lldp-multicast-address"),
        ("nxos", NEXUS + "eapol mac-address 0180.c200.0001 ethertype 0x5ff"),
        ("nxos", NEXUS + "eapol mac-address 0000.0000.0000"),
        ("nxos", "interface port-channel1\n eapol mac-address broadcast-address"),
        ("nxos", NEXUS + "eapol eth-type 0x888f"),
        ("iosxe", PORT + "eapol mac-address broadcast-address"),
        ("iosxe", PORT + "macsec dot1q-in-clear 2"),
        ("iosxe", PORT + "eapol destination-address 0000.0000.0000"),
        ("iosxe", PORT + "eapol eth-type 0x05FF"),
        ("iosxe", PORT + "eapol eth-type 0x10000"),
        ("iosxe", PORT + "macsec network-link\n mka policy X\n macsec"),
        ("iosxe", "interface Loopback2\n macsec"),
        ("iosxe", "interface GigabitEthernet0/0/1.1\n macsec dot1q-in-clear 1"),
        ("iosxe", "interface GigabitEthernet0/0/1.2\n eapol eth-type 0xB860"),
        (
            "iosxe",
            PORT
            + "macsec dot1q-in-clear 1\n!\ninterface GigabitEthernet0/0/1.7\n encapsulation dot1q 410 native",
        ),
        ("iosxe", PORT + "macsec\n mka pre-shared-key key-chain LOCAL key-string SENTINEL_PRIVATE"),
        ("iosxe_sdwan", "interface GigabitEthernet0/0/1.1\n macsec"),
        ("ios", PORT + "macsec dot1q-in-clear 1"),
        ("iosxr", "interface HundredGigE0/0/0/4\n eapol destination-address broadcast-address"),
    ],
)
def test_unsupported_scope_or_ambiguous_fields_fail_before_rendering(platform, raw):
    with pytest.raises(ConfigError) as err:
        parse(platform, raw)
    assert "SENTINEL_PRIVATE" not in str(err.value)


def test_peer_check_distinguishes_missing_zero_and_different_offsets():
    explicit = check_macsec_pair("nxos", NX, "iosxr", XR)
    assert (
        explicit.passed_pair_checks and "eapol-ethertype-not-explicit-on-both" in explicit.reviews
    )
    implicit = check_macsec_pair(
        "nxos", NX, "iosxr", XR.replace(" conf-offset CONF-OFFSET-0\n", "")
    )
    assert not implicit.passed_pair_checks
    assert "macsec-offset-bytes-not-explicit-on-both" in implicit.reviews
    for other in ("30", "50"):
        mismatch = check_macsec_pair("nxos", NX, "iosxr", XR.replace("OFFSET-0", "OFFSET-" + other))
        assert not mismatch.passed_pair_checks
        assert "macsec-offset-bytes-mismatch" in mismatch.issues


def test_explicit_wan_role_has_its_own_enablement_and_ether_type_checks():
    documented = check_macsec_pair("nxos", NX, "iosxe", XE)
    assert not documented.passed_pair_checks and not documented.issues
    assert "macsec-offset-bytes-not-explicit-on-both" in documented.reviews
    no_offset = NX.replace(" conf-offset CONF-OFFSET-0\n", "")
    matched = check_macsec_pair("nxos", no_offset, "iosxe", XE)
    assert matched.passed_pair_checks
    assert "left-nxos-macsec-eapol-port-scope-and-asic-review-required" in matched.reviews
    directional = check_macsec_pair(
        "nxos", no_offset, "iosxe", XE.replace("0180.c200.0004", "broadcast-address")
    )
    assert "eapol-destination-differs-by-direction" in directional.reviews
    unspecified = check_macsec_pair(
        "nxos", no_offset, "iosxe", XE.replace(" eapol destination-address 0180.c200.0004\n", "")
    )
    assert "eapol-destination-not-explicit-on-both" in unspecified.reviews
    bad = check_macsec_pair("nxos", no_offset, "iosxe", XE.replace("0x888F", "0x888E"))
    assert not bad.passed_pair_checks and "eapol-ethertype-mismatch" in bad.issues
    for sensitive in ("LOCAL-XE", "LOCAL-NX", "0180.c200.0004", "Ethernet1/11"):
        assert sensitive not in repr(bad)
    missing = check_macsec_pair("nxos", no_offset, "iosxe", XE.replace(" macsec\n", ""))
    assert not missing.passed_pair_checks
    extra = check_macsec_pair("nxos", no_offset, "iosxe", XE + PORT + "macsec\n")
    assert "right-attachment-count-invalid" in extra.issues


def test_clear_tags_and_protocol_exceptions_are_checked_separately():
    left = XR.replace(
        " security-policy", " vlan-tags-in-clear 2\n allow lldp-in-clear\n security-policy"
    )
    right = XR.replace("priority 96", "priority 32").replace(
        " security-policy", " vlan-tags-in-clear 1\n security-policy"
    )
    result = check_macsec_pair("iosxr", left, "iosxr", right)
    assert "macsec-clear-tag-policy-mismatch" in result.issues
    assert "macsec-lldp-clear-exception-asymmetric" in result.reviews
    flags = check_device("iosxr", left.replace("OFFSET-0", "OFFSET-50")).candidate.issues
    assert "macsec-unencrypted-prefix-review-required" in flags
    assert "iosxr-macsec-lldp-in-clear-review-required" in flags
    assert "iosxr-macsec-visible-vlan-tags-review-required" in flags
    assert (
        "macsec-unencrypted-prefix-review-required"
        not in check_device("iosxr", left).candidate.issues
    )


@pytest.mark.parametrize(
    "os,raw",
    [
        ("iosxe", PORT + "eapol destination-address broadcast-address"),
        ("nxos", NEXUS + "eapol mac-address broadcast-address"),
    ],
)
def test_transport_alone_cannot_disappear_on_another_platform(os, raw):
    data = parse(os, raw)
    for target in set(PLATFORMS) - {os}:
        with pytest.raises(ConfigError):
            translate(target, data)
