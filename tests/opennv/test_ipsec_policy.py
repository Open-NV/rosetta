"""Non-secret policy projection, profile binding and dependency boundaries."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.references import ReferenceIssue, check_references
from opennv_rosetta.render import normalized

FIXTURES = Path(__file__).parents[2] / "fixtures/research"
PROFILES = ("ios", "iosxe", "iosxe_sdwan", "eos")
CASES = [
    (
        profile,
        next(
            case
            for case in json.loads((FIXTURES / f"{profile}.json").read_text())
            if case["feature"] == "ipsec-and-ike"
        ),
    )
    for profile in PROFILES
]
IOSXE = """crypto ikev2 proposal LAB-IKE
 encryption aes-cbc-256 aes-cbc-128
 integrity sha256 sha512
 group 14 19
crypto ikev2 policy LAB-POLICY
 proposal LAB-IKE
crypto ikev2 profile LAB-PROFILE
 match identity remote address 192.0.2.1 255.255.255.255
 authentication local pre-share
 authentication remote pre-share
 keyring local LAB-KEYRING
 lifetime 3600
crypto ipsec transform-set LAB-ESP esp-gcm 256
 mode tunnel
crypto ipsec profile LAB-IPSEC
 set transform-set LAB-ESP
 set ikev2-profile LAB-PROFILE
 set pfs group14
 set security-association lifetime seconds 3600
 set security-association lifetime kilobytes disable
 set security-association replay window-size 512
"""
EOS = """ip security
   encryption key-length aligned
   ike policy LAB-IKE
      encryption aes256
      integrity sha256
      dh-group 14
      version 2
   sa policy LAB-SA
      esp encryption aes256
      esp integrity sha256
      pfs dh-group 14
      sa lifetime 30 minutes
   profile LAB-PROFILE
      ike-policy LAB-IKE
      sa-policy LAB-SA
      mode tunnel
      connection add
"""


def roundtrip(profile, source):
    model = parse(profile, source)
    rendered = translate(profile, model)
    assert normalized(parse(profile, rendered)) == normalized(model)
    return model, rendered


@pytest.mark.parametrize(("profile", "case"), CASES, ids=[profile for profile, _ in CASES])
def test_existing_non_secret_fragments(profile, case):
    model, _ = roundtrip(profile, case["native"])
    assert model[ROOT]["ipsec"]["profile"] == profile
    assert model == merge(model, model)
    for target in set(PROFILES) - {profile} | {"iosxr"}:
        with pytest.raises(ConfigError):
            translate(target, model)
    outcome = check_device(profile, case["native"])
    assert outcome.candidate.round_trip
    assert "ipsec-ike-peer-authentication-and-tunnel-review-required" in outcome.candidate.issues


def test_autonomous_ike_and_ipsec_dependencies():
    model, rendered = roundtrip("iosxe", IOSXE)
    policy = model[ROOT]["ipsec"]
    assert policy["ike-proposal"][0]["encryption"] == ["aes-cbc-256", "aes-cbc-128"]
    assert policy["ike-proposal"][0]["group"] == [14, 19]
    assert policy["transform-set"][0]["key-bits"] == 256
    assert policy["ipsec-profile"][0]["sa-volume-disabled"] is True
    assert set(check_references(model)) == {
        ReferenceIssue("ipsec-external-ike-keyring", 1),
        ReferenceIssue("ipsec-external-ike-authentication-material", 1),
    }
    assert check_device("iosxe", IOSXE, readback=rendered).comparison in {
        "identical",
        "equivalent-model",
    }
    missing = parse("iosxe", IOSXE.replace("set transform-set LAB-ESP", "set transform-set ABSENT"))
    assert ReferenceIssue("ipsec-transform-set", 1) in check_references(missing)
    missing = parse(
        "iosxe", IOSXE.replace("set ikev2-profile LAB-PROFILE", "set ikev2-profile ABSENT")
    )
    assert ReferenceIssue("ipsec-ike-profile", 1) in check_references(missing)


def test_documented_gcm_proposal_constraints_and_order():
    native = """crypto ikev2 proposal LAB-GCM
 encryption aes-gcm-256 aes-gcm-128
 prf sha384 sha256
 group 19 20
crypto ikev2 policy LAB-POLICY
 proposal LAB-GCM
 proposal LAB-FALLBACK
"""
    model, _ = roundtrip("iosxe", native)
    assert model[ROOT]["ipsec"]["ike-policy"][0]["proposal"] == ["LAB-GCM", "LAB-FALLBACK"]
    assert check_references(model) == (ReferenceIssue("ipsec-ike-proposal", 1),)
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)


def test_classic_ikev2_and_legacy_algorithm_review():
    source = """crypto ikev2 proposal LAB-IKE
 encryption aes-cbc-256
 integrity sha256
 group 14
crypto ipsec transform-set LAB-AES esp-aes 256 esp-sha-hmac
 mode transport
"""
    model, _ = roundtrip("ios", source)
    assert model[ROOT]["ipsec"]["ike-proposal"][0]["group"] == [14]
    check = check_device("ios", source)
    assert "ipsec-legacy-cryptographic-suite-review-required" in check.candidate.issues


@pytest.mark.parametrize("profile", ("ios", "iosxe", "iosxe_sdwan"))
def test_legacy_ikev1_is_unsupported(profile):
    with pytest.raises(ConfigError):
        parse(profile, "crypto isakmp policy 22\n group 2\n")


def test_eos_legacy_ike_version_is_unsupported():
    with pytest.raises(ConfigError):
        parse("eos", EOS.replace("version 2", "version 1"))


def test_eos_ike_sa_and_reference_scope():
    model, _ = roundtrip("eos", EOS)
    data = model[ROOT]["ipsec"]
    assert data["key-length-aligned"] is True
    assert data["eos-sa-policy"][0]["lifetime-unit"] == "minutes"
    assert check_references(model) == (
        ReferenceIssue("eos-ipsec-external-authentication-material", 1),
    )
    check = check_device("eos", EOS.replace("encryption aes256", "encryption aes128", 1))
    assert "eos-ipsec-incompatible-key-length-alignment" in check.candidate.issues


def test_xr_inline_fixture_is_not_generalized():
    with pytest.raises(ConfigError):
        parse("iosxr", "crypto ipsec transform-set LAB-ESP esp-aes 256 esp-sha-hmac")


@pytest.mark.parametrize(
    ("profile", "native"),
    [
        ("iosxe", IOSXE.replace("encryption aes-cbc-256 aes-cbc-128", "encryption aes-gcm-256")),
        ("iosxe", IOSXE.replace("esp-gcm 256", "esp-gcm 256 esp-sha-hmac")),
        ("iosxe", IOSXE.replace("esp-gcm 256", "esp-gcm 192")),
        ("iosxe", IOSXE.replace("esp-gcm 256", "esp-aes 512")),
        ("iosxe", IOSXE.replace("group 14 19", "group 14 99")),
        ("iosxe", IOSXE.replace("lifetime 3600", "lifetime 59")),
        ("iosxe", IOSXE.replace("proposal LAB-IKE", "proposal LAB-IKE LAB-SECOND", 1)),
        ("iosxe", IOSXE.replace("keyring local LAB-KEYRING", "keyring local LAB-KEYRING extra")),
        (
            "iosxe",
            IOSXE.replace("authentication remote pre-share", "authentication remote NEVER-EXPORT"),
        ),
        (
            "iosxe",
            IOSXE
            + "crypto ikev2 keyring LAB-SECRET\n peer LAB-PEER\n  pre-shared-key TEST-CANARY\n",
        ),
        ("iosxe", IOSXE + "crypto ipsec transform-set LAB-ESP esp-gcm 256\n"),
        ("iosxe", IOSXE.replace(" group 14 19", "  group 14 19")),
        ("iosxe", IOSXE.replace("512", "513")),
        ("ios", "crypto ikev2 proposal LAB-A\n encryption aes-gcm-256\n prf sha384\n group 14"),
        ("iosxe_sdwan", IOSXE),
        ("eos", EOS + "ip security\n   encryption key-length aligned\n"),
        ("eos", EOS.replace("connection add", "shared-key TEST-CANARY")),
        ("eos", EOS.replace("sa lifetime 30 minutes", "sa lifetime 0 minutes")),
        ("eos", EOS.replace("   sa policy LAB-SA", "      sa policy LAB-SA")),
        ("eos", "ip security\n encryption key-length malformed"),
    ],
)
def test_malformed_or_unmodeled_secret_commands_fail_closed(profile, native):
    with pytest.raises(ConfigError) as caught:
        parse(profile, native)
    assert "TEST-CANARY" not in str(caught.value)
    assert "NEVER-EXPORT" not in str(caught.value)


def test_edited_model_validation_and_merge():
    model, _ = roundtrip("iosxe", IOSXE)
    update = deepcopy(model)
    update[ROOT]["ipsec"]["ike-profile"][0]["lifetime"] = 7200
    assert "lifetime 7200" in translate("iosxe", update)
    with pytest.raises(ConfigError):
        merge(update, model)
    update[ROOT]["ipsec"]["ike-profile"][0]["authentication-local"] = "secret"
    with pytest.raises(ConfigError):
        translate("iosxe", update)
