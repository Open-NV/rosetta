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


VYOS_A = Path("fixtures/devices/macsec/vyos-a.set").read_text()
VYOS_B = Path("fixtures/devices/macsec/vyos-b.set").read_text()


def test_vyos_public_mka_pair_has_no_implicit_provisioning_or_traffic_claim():
    from opennv_rosetta.vyos_paths import require_valid

    assert require_valid(VYOS_A).valid and require_valid(VYOS_B).valid
    result = check_macsec_pair("vyos", VYOS_A, "vyos", VYOS_B)
    assert result.passed_pair_checks and not result.issues
    for side in ("left", "right"):
        assert f"{side}-external-mka-provisioning-review-required" in result.reviews
        assert f"{side}-logical-interface-traffic-selection-review-required" in result.reviews
    for name in ("macsec0", "macsec7", "eth1", "eth2", "Partner", "gcm-aes-256"):
        assert name not in repr(result)


@pytest.mark.parametrize("peer", ["iosxe", "iosxr", "nxos"])
@pytest.mark.parametrize("reverse", [False, True])
def test_vyos_and_cisco_use_explicit_common_suite(peer, reverse):
    other = CASES[peer][f"{peer}-macsec-link-b"]

    def compare(native):
        if reverse:
            return check_macsec_pair(peer, other, "vyos", native)
        return check_macsec_pair("vyos", native, peer, other)

    success = compare(VYOS_A)
    assert success.passed_pair_checks
    assert "cross-platform-interoperability-review-required" in success.reviews
    assert "cipher-suite-mismatch" in compare(VYOS_A.replace("aes-256", "aes-128")).issues
    assert (
        "key-server-priority-not-distinct"
        in compare(VYOS_A.replace("priority 10", "priority 96")).issues
    )
    assert (
        "replay-window-differs-by-direction"
        in compare(VYOS_A.replace("window 64", "window 32")).reviews
    )


@pytest.mark.parametrize(
    "source,issue",
    [
        (VYOS_A.split("\n", 1)[1], "left-source-interface-unresolved"),
        (VYOS_A + "set interfaces ethernet eth1 disable\n", "left-attachment-shutdown"),
        (VYOS_A + "set interfaces macsec macsec0 disable\n", "left-logical-interface-shutdown"),
        (
            VYOS_A.replace("set interfaces macsec macsec0 security encrypt\n", ""),
            "left-encryption-not-enabled",
        ),
        (
            VYOS_A.replace("mka priority 10", "static peer LAB mac 02:00:00:00:00:01"),
            "left-static-peer-outside-mka-profile",
        ),
        (VYOS_A + VYOS_B, "left-attachment-count-invalid"),
        (
            VYOS_A + "set interfaces macsec macsec0 security mka cak DO-NOT-ECHO\n",
            "left-configuration-invalid",
        ),
        (VYOS_A.replace("eth1", "eth01"), "left-attachment-not-physical"),
    ],
)
def test_vyos_pair_rejects_unresolved_ambiguous_or_disabled_encrypted_links(source, issue):
    result = check_macsec_pair("vyos", source, "vyos", VYOS_B)
    assert not result.passed_pair_checks and issue in result.issues
    assert "DO-NOT-ECHO" not in repr(result)


@pytest.mark.parametrize(
    "key,review",
    [
        ("mka priority", "key-server-priority-not-explicit-on-both"),
        ("security cipher", "cipher-suite-not-explicit"),
    ],
)
def test_vyos_no_implicit_priority_or_cipher(key, review):
    text = "\n".join(line for line in VYOS_A.splitlines() if key not in line) + "\n"
    result = check_macsec_pair("vyos", text, "vyos", VYOS_B)
    assert not result.passed_pair_checks and review in result.reviews


def test_device_flags_vyos_authentication_only_and_disabled_parent():
    from opennv_rosetta import check_device

    auth = VYOS_A.replace("set interfaces macsec macsec0 security encrypt\n", "")
    assert (
        "macsec-authentication-only-review-required" in check_device("vyos", auth).candidate.issues
    )
    for link in ("ethernet eth1", "macsec macsec0"):
        disabled = VYOS_A + f"set interfaces {link} disable\n"
        assert "macsec-disabled-interface" in check_device("vyos", disabled).candidate.issues


SONIC_A = Path("fixtures/devices/macsec/sonic-a.json").read_text()
SONIC_B = Path("fixtures/devices/macsec/sonic-b.json").read_text()


def test_sonic_pair_resolves_different_local_names():
    result = check_macsec_pair("sonic", SONIC_A, "sonic", SONIC_B)
    assert result.passed_pair_checks and not result.issues
    assert {
        "left-sonic-template-provisioning-required",
        "right-sonic-template-provisioning-required",
    } <= set(result.reviews)
    assert "replay-window-not-explicit-on-both" not in result.reviews
    assert not any(
        value in repr(result) for value in ("LAB_METRO", "LAB_CAMPUS", "Ethernet", "GCM", "LAB_CAK")
    )


@pytest.mark.parametrize("profile", ["iosxr", "iosxe", "nxos"])
def test_sonic_cisco_peer_comparison(profile):
    other = CASES[profile][f"{profile}-macsec-link-b"]
    result = check_macsec_pair("sonic", SONIC_A, profile, other)
    assert result.passed_pair_checks
    assert "cross-platform-interoperability-review-required" in result.reviews


@pytest.mark.parametrize(
    ("change", "issue"),
    [
        ({"priority": "96"}, "key-server-priority-not-distinct"),
        ({"policy": "integrity_only"}, "left-encryption-not-enabled"),
        ({"policy": None}, "left-encryption-not-explicit"),
        ({"cipher_suite": "GCM-AES-XPN-256"}, "cipher-suite-mismatch"),
        ({"primary_cak": "unexpected-literal"}, "left-configuration-invalid"),
    ],
)
def test_sonic_pair_rejects_mismatches_without_echo(change, issue):
    data = json.loads(SONIC_A)
    profile = data["MACSEC_PROFILE"]["LAB_METRO"]
    for field, value in change.items():
        if value is None:
            del profile[field]
        else:
            profile[field] = value
    result = check_macsec_pair("sonic", json.dumps(data), "sonic", SONIC_B)
    assert not result.passed_pair_checks and issue in result.issues
    assert "unexpected-literal" not in str(result)


def test_sonic_unresolved_binding_and_fallback():
    data = json.loads(SONIC_A)
    data["PORT"]["Ethernet4"]["macsec"] = "ABSENT"
    result = check_macsec_pair("sonic", json.dumps(data), "sonic", SONIC_B)
    assert result.issues == ("left-local-policy-reference-unresolved",)
    data = json.loads(SONIC_A)
    data["MACSEC_PROFILE"]["LAB_METRO"].update(
        fallback_cak="${LAB_FALLBACK_CAK_256_HEX}",
        fallback_ckn="${LAB_FALLBACK_CKN_HEX}",
        replay_window="32",
    )
    result = check_macsec_pair("sonic", json.dumps(data), "sonic", SONIC_B)
    assert {"fallback-key-coverage-asymmetric", "replay-window-differs-by-direction"} <= set(
        result.reviews
    )
