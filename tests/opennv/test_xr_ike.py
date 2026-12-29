from __future__ import annotations

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.xr_ike import Projection, render, validate

BASE = """ikev2 proposal LAB-IKE prf sha-256,sha-384
ikev2 proposal LAB-IKE dh-group 19,20
ikev2 proposal LAB-IKE integrity sha-256,sha-384
ikev2 proposal LAB-IKE encryption aes-cbc-128,aes-cbc-256
ikev2 proposal LAB-IKE-ALT prf sha-512
ikev2 proposal LAB-IKE-ALT dh-group 21
ikev2 proposal LAB-IKE-ALT integrity sha-512
ikev2 proposal LAB-IKE-ALT encryption aes-cbc-192
ikev2 policy LAB-IKE-POLICY match address local 198.51.100.1
ikev2 policy LAB-IKE-POLICY match fvrf any
ikev2 policy LAB-IKE-POLICY proposal LAB-IKE
ikev2 policy LAB-IKE-POLICY proposal LAB-IKE-ALT
ipsec transform-set LAB-ESP mode tunnel
ipsec transform-set LAB-ESP transform esp-256-aes esp-hmac-sha-256
"""


def project(text):
    projection = Projection("iosxr")
    residual = [
        statement
        for statement in inspect("iosxr", text).statements
        if not projection.consume(statement)
    ]
    return projection.data(), residual


def test_ncs540_documented_global_policy_subset_round_trips():
    data, residual = project(BASE)
    assert not residual
    assert data["profile"] == "iosxr"
    assert data["ikev2-proposal"][0] == {
        "name": "LAB-IKE",
        "prf": ["sha-256", "sha-384"],
        "dh-group": [19, 20],
        "integrity": ["sha-256", "sha-384"],
        "encryption": ["aes-cbc-128", "aes-cbc-256"],
    }
    assert data["ikev2-policy"] == [
        {
            "name": "LAB-IKE-POLICY",
            "local-address": "198.51.100.1",
            "fvrf": "any",
            "proposal": ["LAB-IKE", "LAB-IKE-ALT"],
        }
    ]
    assert data["transform-set"] == [
        {
            "name": "LAB-ESP",
            "mode": "tunnel",
            "transform": ["esp-256-aes", "esp-hmac-sha-256"],
        }
    ]
    assert project(render("iosxr", data))[0] == data
    validate(data)


def test_documented_esp_transform_alternatives_are_limited_and_round_trip():
    text = BASE + (
        "ipsec transform-set LAB-ESP-ALT mode tunnel\n"
        "ipsec transform-set LAB-ESP-ALT transform esp-192-aes esp-hmac-sha1\n"
    )
    data, residual = project(text)
    assert not residual
    assert data["transform-set"][1]["transform"] == ["esp-192-aes", "esp-hmac-sha1"]
    assert project(render("iosxr", data))[0] == data


@pytest.mark.parametrize(
    "line",
    [
        "ikev2 proposal LAB encryption aes-cbc-256",  # incomplete proposal
        "ikev2 proposal LAB encryption aes-cbc-256,",
        "ikev2 proposal LAB encryption aes-cbc-256,aes-cbc-256",
        "ikev2 proposal LAB encryption aes-cbc-256 integrity sha-256",
        "ikev2 proposal LAB encryption aes-cbc-256 dh-group 14",
        "ikev2 proposal LAB prf md5",
        "ikev2 proposal LAB encryption aes-gcm-128 integrity md5",
        "ikev2 proposal LAB dh-group 22",
        "ikev2 policy LAB match fvrf default",
        "ikev2 policy LAB match address local 2001:db8::1",
        "ikev2 policy LAB match address local 198.51.100.999",
        "ipsec transform-set LAB mode transport",
        "ipsec transform-set LAB transform esp-128-aes esp-hmac-sha-256",
        "ipsec transform-set LAB transform esp-256-aes esp-hmac-sha-1",
        "ipsec transform-set LAB transform esp-256-aes",
    ],
)
def test_unsupported_or_malformed_commands_fail_closed(line):
    projection = Projection("iosxr")
    with pytest.raises(ConfigError):
        for statement in inspect("iosxr", line).statements:
            projection.consume(statement)
        projection.data()


def test_unresolved_policy_proposal_fails():
    native = """ikev2 proposal LAB prf sha-256
ikev2 proposal LAB dh-group 20
ikev2 proposal LAB integrity sha-256
ikev2 proposal LAB encryption aes-cbc-256
ikev2 policy POLICY match address local 198.51.100.1
ikev2 policy POLICY match fvrf any
ikev2 policy POLICY proposal MISSING
ipsec transform-set ESP mode tunnel
ipsec transform-set ESP transform esp-256-aes esp-hmac-sha-256
"""
    with pytest.raises(ConfigError, match="undefined proposal"):
        project(native)


def test_duplicate_object_or_policy_fields_fail():
    cases = (
        BASE + "ikev2 proposal LAB-IKE prf sha-512\n",
        BASE + "ikev2 policy LAB-IKE-POLICY match fvrf any\n",
        BASE + "ipsec transform-set LAB-ESP mode tunnel\n",
    )
    for native in cases:
        with pytest.raises(ConfigError):
            project(native)


def test_historical_cisco8000_crypto_transform_fragment_remains_unconsumed():
    old = "crypto ipsec transform-set LAB-ESP esp-aes 256 esp-sha-hmac"
    projection = Projection("iosxr")
    residual = [
        statement
        for statement in inspect("iosxr", old).statements
        if not projection.consume(statement)
    ]
    assert [statement.command for statement in residual] == [old]
    assert projection.data() is None


def test_keyrings_and_credential_bearing_commands_are_outside_the_projection():
    native = "keyring LAB-KEYS peer LAB-REMOTE pre-shared-key DO-NOT-EXPORT"
    projection = Projection("iosxr")
    residual = [
        statement
        for statement in inspect("iosxr", native).statements
        if not projection.consume(statement)
    ]
    assert len(residual) == 1
    assert projection.data() is None


def test_wrong_profile_rejects():
    with pytest.raises(ConfigError):
        Projection("iosxe")
    with pytest.raises(ConfigError):
        render("iosxe", project(BASE)[0])
