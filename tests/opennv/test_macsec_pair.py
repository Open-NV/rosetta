"""MACsec pair checks expose codes, never configuration identifiers or values."""

import json
from dataclasses import asdict
from pathlib import Path

import pytest

from opennv_rosetta.macsec_pair import check_macsec_pair

CASES = {
    profile: {
        row["id"]: row["native"]
        for row in json.loads(Path(f"fixtures/hardware/{profile}.json").read_text())
        if "macsec" in row["id"]
    }
    for profile in ("iosxe", "nxos", "iosxr", "eos")
}


def pair(left="iosxe", right="nxos", left_suffix="a", right_suffix="b"):
    a = CASES[left][f"{left}-macsec-link-{left_suffix}"]
    b = CASES[right][f"{right}-macsec-link-{right_suffix}"]
    return check_macsec_pair(left, a, right, b)


@pytest.mark.parametrize(
    ("left", "right"),
    [("iosxe", "nxos"), ("iosxe", "iosxr"), ("nxos", "iosxr")],
)
def test_documented_cisco_profiles_compare_common_explicit_cipher_and_priority(left, right):
    result = pair(left, right)
    assert result.passed_pair_checks
    assert "key-server-priority-not-explicit-on-both" not in result.reviews


def test_explicit_cipher_mismatch_fails_pair_check():
    left = CASES["nxos"]["nxos-macsec-link-a"]
    right = CASES["iosxr"]["iosxr-macsec-link-b"].replace("GCM-AES-256", "GCM-AES-128")
    result = check_macsec_pair("nxos", left, "iosxr", right)
    assert not result.passed_pair_checks
    assert result.issues == ("cipher-suite-mismatch",)


def test_equal_key_server_priorities_fail_pair_check():
    left = CASES["nxos"]["nxos-macsec-link-a"]
    right = CASES["iosxr"]["iosxr-macsec-link-b"].replace("priority 96", "priority 32")
    result = check_macsec_pair("nxos", left, "iosxr", right)
    assert not result.passed_pair_checks
    assert result.issues == ("key-server-priority-not-distinct",)


def test_explicit_cipher_is_required_for_pass():
    right = CASES["iosxr"]["iosxr-macsec-link-b"].replace(" cipher-suite GCM-AES-256\n", "")
    result = check_macsec_pair("nxos", CASES["nxos"]["nxos-macsec-link-a"], "iosxr", right)
    assert not result.passed_pair_checks
    assert "cipher-suite-not-explicit" in result.reviews


def test_explicit_priority_is_required_for_pass():
    right = CASES["iosxr"]["iosxr-macsec-link-b"].replace(" key-server-priority 96\n", "")
    result = check_macsec_pair("nxos", CASES["nxos"]["nxos-macsec-link-a"], "iosxr", right)
    assert not result.passed_pair_checks
    assert "key-server-priority-not-explicit-on-both" in result.reviews


def test_explicit_failure_policy_mismatch_fails_pair_check():
    left = CASES["nxos"]["nxos-macsec-link-a"]
    right = CASES["iosxr"]["iosxr-macsec-link-b"].replace("must-secure", "should-secure")
    result = check_macsec_pair("nxos", left, "iosxr", right)
    assert not result.passed_pair_checks
    assert result.issues == ("failure-policy-mismatch",)


def test_replay_window_difference_is_a_directional_review():
    result = pair("iosxe", "nxos")
    assert result.passed_pair_checks
    assert "replay-window-differs-by-direction" in result.reviews


def test_nxos_peer_cipher_enforcement_intersects_other_endpoint_suite():
    left = CASES["nxos"]["nxos-macsec-link-a"].replace(
        " cipher-suite GCM-AES-256\n",
        " cipher-suite enforce-peer GCM-AES-256\n",
    )
    result = check_macsec_pair("nxos", left, "iosxr", CASES["iosxr"]["iosxr-macsec-link-b"])
    assert result.passed_pair_checks


def test_nxos_peer_cipher_enforcement_without_intersection_fails():
    left = CASES["nxos"]["nxos-macsec-link-a"].replace(
        " cipher-suite GCM-AES-256\n",
        " cipher-suite enforce-peer GCM-AES-128\n",
    )
    result = check_macsec_pair("nxos", left, "iosxr", CASES["iosxr"]["iosxr-macsec-link-b"])
    assert not result.passed_pair_checks
    assert result.issues == ("cipher-suite-mismatch",)


def test_shutdown_attachment_fails_pair_check():
    left = CASES["nxos"]["nxos-macsec-link-a"].replace(
        " macsec keychain LAB-MKA policy LAB-WAN\n",
        " macsec keychain LAB-MKA policy LAB-WAN\n shutdown\n",
    )
    result = check_macsec_pair("nxos", left, "iosxr", CASES["iosxr"]["iosxr-macsec-link-b"])
    assert not result.passed_pair_checks
    assert result.issues == ("left-attachment-shutdown",)


def test_non_physical_attachment_fails_pair_check():
    left = CASES["iosxr"]["iosxr-macsec-link-a"].replace("HundredGigE0/0/0/1", "Loopback0")
    result = check_macsec_pair("iosxr", left, "nxos", CASES["nxos"]["nxos-macsec-link-b"])
    assert not result.passed_pair_checks
    assert result.issues == ("left-attachment-not-physical",)


def test_omitted_failure_policy_remains_a_review():
    result = pair("iosxe", "nxos")
    assert result.passed_pair_checks
    assert "failure-policy-not-explicit-on-both" in result.reviews


def test_unresolved_local_policy_or_invalid_attachment_fails_closed():
    native = CASES["nxos"]["nxos-macsec-link-a"].replace(
        "macsec keychain LAB-MKA policy LAB-WAN", "macsec keychain LAB-MKA policy MISSING"
    )
    result = check_macsec_pair("nxos", native, "iosxr", CASES["iosxr"]["iosxr-macsec-link-b"])
    assert not result.passed_pair_checks
    assert result.issues == ("left-local-policy-reference-unresolved",)


def test_unsupported_profile_is_rejected_without_echoing_input():
    supplied = "device-secret-policy-name"
    result = check_macsec_pair("ios", supplied, "nxos", CASES["nxos"]["nxos-macsec-link-a"])
    assert not result.passed_pair_checks
    assert result.issues == ("left-profile-unsupported",)
    assert supplied not in repr(result)


def test_result_contains_only_static_codes():
    result = pair("iosxe", "iosxr")
    serialized = repr(asdict(result))
    for private_value in ("LAB-WAN", "LAB-MKA", "TenGigabitEthernet", "GCM-AES-256"):
        assert private_value not in serialized


def test_eos_profile_and_nexus_xpn_intersection():
    left = CASES["eos"]["eos-macsec-endpoint-a"]
    other = CASES["eos"]["eos-macsec-endpoint-b"]
    same = check_macsec_pair("eos", left, "eos", other)
    assert same.passed_pair_checks
    assert "left-profile-key-source-review-required" in same.reviews
    nexus = CASES["nxos"]["nxos-macsec-link-b"]
    incompatible = check_macsec_pair("eos", left, "nxos", nexus)
    assert not incompatible.passed_pair_checks and "cipher-suite-mismatch" in incompatible.issues
    xpn = nexus.replace(
        "cipher-suite GCM-AES-256", "cipher-suite enforce-peer GCM-AES-XPN-256 GCM-AES-XPN-128"
    )
    compatible = check_macsec_pair("eos", left, "nxos", xpn)
    assert compatible.passed_pair_checks
    assert "cross-platform-interoperability-review-required" in compatible.reviews
    assert "failure-policy-not-explicit-on-both" in compatible.reviews
    assert not check_macsec_pair(
        "eos", left.replace("Ethernet1", "Ethernet1.100"), "nxos", xpn
    ).passed_pair_checks
