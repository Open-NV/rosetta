"""Cisco IOS XE SD-Routing SSL proxy configuration parsing and validation."""

from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.openconfig import to_openconfig

PROFILE = "xe-sd-routing"
KEY = "ssl-proxy"
NATIVE = """sslproxy
 enable
 ca-cert-bundle /bootflash/vmanage-admin/lab.pem
 ca-tp-label LAB-CA
 eckey-type P256
 rsa-key-modulus 2048
 certificate-lifetime 1
 settings minimum-tls-ver TLSv1.2
 settings failure-mode close
"""
MODEL = {
    ROOT: {
        PROFILE: {
            "profile": "iosxe",
            KEY: {
                "enabled": True,
                "ca-cert-bundle": "/bootflash/vmanage-admin/lab.pem",
                "ca-tp-label": "LAB-CA",
                "eckey-type": "P256",
                "rsa-key-modulus": 2048,
                "certificate-lifetime": 1,
                "minimum-tls-version": "tlsv1.2",
                "failure-mode": "close",
            },
        }
    }
}


def test_ssl_proxy_round_trips_without_key_material():
    parsed = parse("iosxe", NATIVE)
    assert parsed == MODEL
    rendered = translate("iosxe", parsed)
    assert parse("iosxe", rendered) == parsed
    assert "private-key" not in rendered and "secret" not in rendered


def test_ssl_proxy_activation_is_not_inferred():
    native = NATIVE.replace(" enable\n", "")
    parsed = parse("iosxe", native)
    assert parsed[ROOT][PROFILE][KEY].get("enabled") is None
    assert " enable\n" not in translate("iosxe", parsed)


@pytest.mark.parametrize(
    "native",
    [
        NATIVE + NATIVE,
        "sslproxy\n",
        "sslproxy\n enable\n sslproxy\n enable\n",
        "sslproxy\n enable\n ca-cert-bundle\n",
        "sslproxy\n enable\n ca-cert-bundle /bootflash/vmanage-admin/lab.pem\n ca-tp-label LAB-CA\n ca-tp-label LAB-CA\n",
        "sslproxy\n enable\n settings\n minimum-tls-ver TLSv1.2\n",
        "interface GigabitEthernet0/0/1\n sslproxy\n",
        "sslproxy\n settings\n  enable\n",
        NATIVE.replace("TLSv1.2", "TLSv1.2 extra"),
    ],
)
def test_duplicate_empty_wrong_parent_and_malformed_native_fail(native):
    with pytest.raises(ConfigError):
        parse("iosxe", native)


@pytest.mark.parametrize(
    "change",
    [
        {"profile": "iosxe_sdwan"},
        {"enabled": False},
        {"minimum-tls-version": "TLSv1.2"},
        {"minimum-tls-version": "tlsv1.3"},
        {"failure-mode": "bypass"},
        {"ca-cert-bundle": ""},
        {"ca-tp-label": "bad label"},
        {"eckey-type": "P123"},
        {"rsa-key-modulus": True},
        {"certificate-lifetime": 0},
        {"private-key": "never-accept-key-material"},
        {"unexpected": True},
    ],
)
def test_model_mutations_fail_validation(change):
    candidate = deepcopy(MODEL)
    candidate[ROOT][PROFILE][KEY].update(change)
    with pytest.raises(ConfigError):
        validate(candidate)


def test_profile_platform_merge_and_openconfig_gates():
    with pytest.raises(ConfigError):
        parse("ios", NATIVE)
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", NATIVE)
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", MODEL)
    with pytest.raises(ConfigError):
        merge(MODEL, parse("iosxe", "sslproxy\n settings failure-mode open\n"))
    with pytest.raises(ConfigError):
        to_openconfig(MODEL, platform="iosxe")


ENROLLMENT = """sd-routing
 enable
 system-ip      192.0.2.11
 site-id         71
 organization-name  "Example Lab"
 vbond name edge.example.test
 vbond port 12346
 wan-interface GigabitEthernet1
 !
 config-template-name BRANCH-TEST
!
"""


def test_enrollment_and_signer_are_distinct_from_installed_certificates():
    text = ENROLLMENT + NATIVE
    report = check_device("iosxe", text, readback=text)
    assert report.comparison == "identical"
    assert {(x.code, x.item) for x in report.candidate.unresolved} == {
        ("sd-routing-tls-signing-trustpoint", 1),
        ("sd-routing-wan-interface", 1),
    }
    assert "LAB-CA" not in str(report)
    text += "!\ninterface GigabitEthernet1\n shutdown\n!\n"
    text += "crypto pki trustpoint LAB-CA\n enrollment terminal\n revocation-check ocsp\n!"
    model = parse("iosxe", text)
    assert model[ROOT][PROFILE]["enrollment"] == {
        "enabled": True,
        "system-ip": "192.0.2.11",
        "site-id": 71,
        "organization-name": "Example Lab",
        "vbond-name": "edge.example.test",
        "vbond-port": 12346,
        "wan-interface": "GigabitEthernet1",
        "config-template-name": "BRANCH-TEST",
    }
    rebuilt = translate("iosxe", model)
    assert parse("iosxe", rebuilt) == model
    report = check_device("iosxe", text, readback=rebuilt)
    assert not report.candidate.unresolved
    assert {
        "sd-routing-manager-enrollment-and-release-review-required",
        "sd-routing-wan-interface-shutdown",
        "sd-routing-tls-policy-consent-and-certificate-review-required",
    } <= set(report.candidate.issues)
    assert not report.passed_offline_checks


def test_issue_codes_track_exception_risk_and_changed_policy_fields():
    weaker = NATIVE.replace("2048", "1024").replace("close", "open")
    weaker += " settings expired-certificate decrypt\n settings certificate-revocation-check none\n"
    weaker += " settings unknown-status drop\n"
    report = check_device("iosxe", NATIVE, readback=weaker)
    assert report.comparison == "different"
    assert set(report.changed_fields) == {
        f"xe-sd-routing/ssl-proxy/{key}"
        for key in (
            "expired-certificate",
            "unknown-status",
            "certificate-revocation-check",
            "rsa-key-modulus",
            "failure-mode",
        )
    }
    assert "sd-routing-tls-failure-may-drop-traffic" in report.candidate.issues
    assert {
        "sd-routing-tls-certificate-exception-review-required",
        "sd-routing-tls-failure-may-bypass-inspection",
        "sd-routing-tls-legacy-parameters-review-required",
        "sd-routing-tls-unknown-status-without-ocsp",
    } <= set(report.readback.issues)
    assert not report.passed_offline_checks


@pytest.mark.parametrize(
    "invalid",
    [
        "site-id 0",
        "site-id 4294967296",
        "site-id 012",
        "system-ip 2001:db8::10",
        "system-ip 192.0.2.256",
        "wan-interface Loopback0",
        "wan-interface Ethernet1;test",
        'organization-name "lab" extra',
        "vbond ip 192.0.2.50\n vbond name duplicate.test",
        "vbond name name..test",
        "vbond port 65536",
        "vbond port 0",
        "enable\n enable",
        "sslproxy\n  enable",
        "validator password <private-input>",
    ],
)
def test_malformed_enrollment_or_unexpected_payload_is_rejected(invalid):
    with pytest.raises(ConfigError) as caught:
        parse("iosxe", "sd-routing\n " + invalid + "\n!")
    assert "private-input" not in str(caught.value)


@pytest.mark.parametrize(
    "bad",
    [
        "ca-cert-bundle /bootflash/vmanage-admin/../secret.pem",
        "ca-cert-bundle /bootflash/vmanage-admin/vendor.pem extra",
        "ca-tp-label TEST;payload",
        "certificate-lifetime 4294967296",
        "certificate-lifetime 01",
        "rsa-key-modulus 2049",
        "settings minimum-tls-version TLSv1.2",
        "settings unsupported-cipher-suites decrypt",
        "settings ca-tp-label TEST",
        "settings minimum-tls-ver TLSv1\n settings minimum-tls-ver tlsv1.2",
        "private-key private-input",
        "-----BEGIN CERTIFICATE-----",
    ],
)
def test_nonreference_content_and_unknown_spellings_are_rejected(bad):
    with pytest.raises(ConfigError) as caught:
        parse("iosxe", "sslproxy\n " + bad + "\n")
    assert "private-input" not in str(caught.value)


def test_roles_cannot_be_combined_even_if_the_cli_overlaps():
    common = "sslproxy\n enable\n settings failure-mode close\n"
    autonomous = parse("iosxe", common)
    edge = parse("iosxe_sdwan", common)
    assert PROFILE in autonomous[ROOT] and "managed-services" in edge[ROOT]
    with pytest.raises(ConfigError):
        merge(autonomous, edge)
    with pytest.raises(ConfigError):
        validate({ROOT: {**autonomous[ROOT], **edge[ROOT]}})
    for platform in ("ios", "nxos", "iosxr", "sonic", "eos", "vyos", "iosxe_sdwan"):
        with pytest.raises(ConfigError):
            translate(platform, autonomous)


def test_published_example_resolves_both_references_but_needs_operator_review():
    source = (Path(__file__).parents[2] / "examples/iosxe-sd-routing-tls.cfg").read_text()
    rebuilt = translate("iosxe", parse("iosxe", source))
    result = check_device("iosxe", source, readback=rebuilt)
    assert result.comparison == "equivalent-model"
    assert not result.candidate.unresolved
    assert "sd-routing-wan-interface-shutdown" in result.candidate.issues
    assert (
        "sd-routing-tls-policy-consent-and-certificate-review-required" in result.candidate.issues
    )
    assert not result.passed_offline_checks
