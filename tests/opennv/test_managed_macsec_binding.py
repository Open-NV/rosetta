"""Managed service-side MACsec command scopes and peer metadata checks."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    check_device,
    parse,
    parse_cli_addon,
    render_cli_addon,
    translate,
    validate,
)
from opennv_rosetta.macsec_pair import check_macsec_pair
from opennv_rosetta.references import check_references

EDGE = "iosxe_sdwan"
BASE = Path(__file__).parents[2] / "fixtures/hardware"
CASES = {
    c["id"].removeprefix("iosxe-sdwan-macsec-"): c["native"]
    for c in json.loads((BASE / "iosxe_sdwan.json").read_text())
    if "-macsec-" in c["id"]
}
A, B = CASES["link-a"], CASES["link-b"]
PORT = "interface TenGigabitEthernet0/0/5\n"


@pytest.mark.parametrize("name", CASES)
def test_managed_policy_attachment_and_template(name):
    native = CASES[name]
    candidate = parse(EDGE, native)
    assert parse_cli_addon(render_cli_addon(candidate)) == candidate
    assert parse(EDGE, translate(EDGE, candidate)) == candidate
    if "interfaces" in candidate[ROOT]:
        assert (
            "sdwan-macsec-manager-key-provisioning-and-physical-link-review-required"
            in check_device(EDGE, native, readback=translate(EDGE, candidate)).candidate.issues
        )
        with pytest.raises(ConfigError):
            translate("iosxe", candidate)


def test_pair_compares_explicit_policies_without_key_material():
    result = check_macsec_pair(EDGE, A, EDGE, B)
    assert result.passed_pair_checks and not result.issues
    assert "left-manager-preview-and-ethernet-transport-review-required" in result.reviews
    for value in ("TenGigabitEthernet", "LAB-A", "PARTNER-A"):
        assert value not in repr(result)
    assert check_references(parse(EDGE, A)) == ()
    x = A.replace(" mka policy PARTNER-A", " mka policy UNDEFINED")
    assert {row.code for row in check_references(parse(EDGE, x))} == {"managed-macsec-policy"}


@pytest.mark.parametrize("peer", ["iosxr", "nxos"])
def test_managed_and_other_explicit_peer_types(peer):
    other = next(
        row["native"]
        for row in json.loads((BASE / (peer + ".json")).read_text())
        if row["id"] == peer + "-macsec-link-a"
    )
    assert not check_macsec_pair(EDGE, A, peer, other).passed_pair_checks
    result = check_macsec_pair(EDGE, A.replace("gcm-aes-128", "gcm-aes-256"), peer, other)
    assert result.passed_pair_checks
    assert "cross-platform-interoperability-review-required" in result.reviews


@pytest.mark.parametrize(
    ("old", "new", "issue"),
    [
        (" macsec\n", "", "right-macsec-not-explicitly-enabled"),
        (" mka policy PARTNER-B", " mka policy UNBOUND", "right-local-policy-reference-unresolved"),
        (" mka policy PARTNER-B\n", "", "right-local-policy-reference-unresolved"),
        (" mka pre-shared-key key-chain LAB-B\n", "", "right-managed-key-chain-reference-absent"),
        (" macsec access-control must-secure\n", "", "right-must-secure-not-explicit"),
        ("must-secure", "should-secure", "failure-policy-mismatch"),
        ("gcm-aes-128", "gcm-aes-256", "cipher-suite-mismatch"),
        ("priority 20", "priority 10", "key-server-priority-not-distinct"),
        (" no shutdown", " shutdown", "right-attachment-shutdown"),
        (" macsec\n", " macsec\n macsec dot1q-in-clear 1\n", "macsec-clear-tag-policy-mismatch"),
    ],
)
def test_pair_checks_do_not_assume_omitted_safety_controls(old, new, issue):
    assert old in B
    result = check_macsec_pair(EDGE, A, EDGE, B.replace(old, new))
    assert not result.passed_pair_checks and issue in result.issues


def test_eapol_mapping_and_omitted_values_are_explicitly_reviewed():
    left = A + " eapol eth-type 0xB860\n"
    mixed = check_macsec_pair(EDGE, left, EDGE, B)
    assert "eapol-ethertype-not-explicit-on-both" in mixed.reviews
    assert (
        "eapol-ethertype-mismatch"
        in check_macsec_pair(EDGE, left, EDGE, B + " eapol eth-type 0x888e\n").issues
    )
    no_policy = check_macsec_pair(EDGE, A, EDGE, CASES["default-template"])
    assert not no_policy.passed_pair_checks


@pytest.mark.parametrize(
    "cmd",
    [
        "macsec",
        "macsec access-control must-secure",
        "macsec dot1q-in-clear 1",
        "mka policy EDGE",
        "mka pre-shared-key key-chain EDGE",
        "eapol eth-type 0xB860",
    ],
)
def test_subinterface_does_not_accept_parent_fields(cmd):
    with pytest.raises(ConfigError):
        parse(EDGE, "interface GigabitEthernet0/1/1.7\n " + cmd + "\n")


@pytest.mark.parametrize(
    "cmd",
    [
        "macsec dot1q-in-clear 2",
        "macsec dot1q-in-clear",
        "macsec network-link",
        "eapol eth-type 0x05ff",
        "eapol eth-type B860",
        "eapol eth-type 0x12345",
        "eapol destination-address invalid",
        "eapol destination-address 0000.0000.0000",
        "mka pre-shared-key key-chain SITE key-string PRIVATE",
        "switchport mode trunk\n switchport trunk native vlan 11\n macsec dot1q-in-clear 1",
    ],
)
def test_unsupported_managed_ethernet_combinations(cmd):
    with pytest.raises(ConfigError):
        parse(EDGE, PORT + " " + cmd + "\n")


@pytest.mark.parametrize(
    "port", ["Port-channel1", "Loopback0", "Vlan2", "Tunnel1", "GigabitEthernet0/0/1.01"]
)
def test_macsec_requires_a_physical_member_or_qualified_override(port):
    with pytest.raises(ConfigError):
        parse(EDGE, f"interface {port}\n macsec replay-protection window-size 32\n")


def test_replay_and_eapol_overrides_retain_distinct_scopes():
    for key, field, values in (
        ("replay-inheritance", "replay-window", [64, 0]),
        ("eapol-override", "eapol-destination", ["bridge-group-address", "lldp-multicast-address"]),
    ):
        model = parse(EDGE, CASES[key])
        assert check_references(model) == ()
        ports = model[ROOT]["interfaces"]["interface"]
        assert [p["config"]["managed-macsec"][field] for p in ports] == values
        ports.pop(0)
        assert {row.code for row in check_references(model)} == {"managed-macsec-parent-interface"}
        ports[0]["config"]["managed-macsec"]["policy"] = "EDGE"
        with pytest.raises(ConfigError):
            validate(model)


def test_member_level_coverage():
    setting = CASES["bundle-members"]
    partial = setting.replace(" macsec\n", "", 1)
    issue = "sdwan-macsec-partial-bundle-protection"
    assert issue not in check_device(EDGE, setting).candidate.issues
    assert issue in check_device(EDGE, partial).candidate.issues
    assert not check_macsec_pair(EDGE, setting, EDGE, A).passed_pair_checks


def test_child_override_does_not_prove_parent_protection():
    source = CASES["replay-inheritance"]
    issue = "sdwan-macsec-parent-activation-unconfirmed"
    inactive = check_device(EDGE, source).candidate.issues
    assert issue in inactive
    assert "sdwan-macsec-strict-replay-window-review-required" in inactive
    enabled = A + PORT.replace("/5", "/5.200") + " macsec replay-protection window-size 1\n"
    assert issue not in check_device(EDGE, enabled).candidate.issues
    disabled = enabled.replace("no shutdown", "shutdown")
    assert "sdwan-macsec-parent-shutdown" in check_device(EDGE, disabled).candidate.issues


def test_one_superficially_complete_member_still_requires_inventory():
    member = A + " channel-group 12 mode active\n"
    issues = check_device(EDGE, member).candidate.issues
    assert "sdwan-macsec-complete-member-inventory-review-required" in issues
    assert "sdwan-macsec-partial-bundle-protection" not in issues
