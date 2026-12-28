"""Validate non-secret template metadata and keep physical claims out of offline checks."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate

FIX = Path(__file__).resolve().parents[2] / "fixtures"
CAPTURE = json.loads((FIX / "captures/sonic/macsec/metadata.json").read_text())
ROW = {
    "primary_cak": "${LAB_CAK_128_HEX}",
    "primary_ckn": "${LAB_CKN_HEX}",
    "cipher_suite": "GCM-AES-128",
    "priority": "0",
    "policy": "security",
}


def native(fields, binding="RED"):
    return json.dumps(
        {"MACSEC_PROFILE": {"RED": fields}, "PORT": {"Ethernet0": {"macsec": binding}}}
    )


@pytest.mark.parametrize("trial", CAPTURE["checks"], ids=lambda t: t["name"])
def test_vs_public_fields_survive_template_round_trip(trial):
    assert trial["exact_match_in_guest"]
    db = trial["public_input"]
    meta = db["MACSEC_PROFILE"]["LAB_PROFILE"]
    width = meta["cipher_suite"].split("-")[-1]
    redacted = {
        **meta,
        "primary_cak": "${LAB_CAK_" + width + "_HEX}",
        "primary_ckn": "${LAB_CKN_HEX}",
    }
    text = json.dumps({**db, "MACSEC_PROFILE": {"LAB_PROFILE": redacted}})
    model = parse("sonic", text)
    assert "LAB_CAK" not in json.dumps(model)
    restored = json.loads(translate("sonic", model))
    fields = restored["MACSEC_PROFILE"]["LAB_PROFILE"]
    assert fields.pop("primary_cak") == redacted["primary_cak"]
    assert fields.pop("primary_ckn") == redacted["primary_ckn"]
    assert restored == db
    checked = check_device("sonic", text).candidate
    assert checked.round_trip and not checked.unresolved and not checked.passed
    assert "sonic-macsec-placeholder-provisioning-required" in checked.issues
    assert "sonic-macsec-physical-port-peer-and-forwarding-review-required" in checked.issues


@pytest.mark.parametrize(
    "suite", ["GCM-AES-128", "GCM-AES-256", "GCM-AES-XPN-128", "GCM-AES-XPN-256"]
)
@pytest.mark.parametrize("size", [0, 4294967295])
def test_fallback_replay_and_rekey(suite, size):
    width = suite.split("-")[-1]
    text = native(
        {
            **ROW,
            "primary_cak": "${LAB_CAK_" + width + "_HEX}",
            "cipher_suite": suite,
            "fallback_cak": "${LAB_FALLBACK_CAK_" + width + "_HEX}",
            "fallback_ckn": "${LAB_FALLBACK_CKN_HEX}",
            "enable_replay_protect": "true",
            "replay_window": str(size),
            "rekey_period": str(size),
            "send_sci": "false",
        }
    )
    model = parse("sonic", text)
    profile = model[ROOT]["sonic-macsec-profile"][0]
    assert profile["replay-window"] == size and profile["fallback"] is True
    assert json.loads(translate("sonic", model)) == json.loads(text)


@pytest.mark.parametrize(
    "field,value",
    [
        ("primary_cak", "0" * 66),
        ("primary_ckn", "0" * 32),
        ("primary_cak", "unused"),
        ("primary_cak", "${LAB_CAK_256_HEX}"),
        ("primary_ckn", "${OTHER}"),
        ("primary_ckn", None),
        ("fallback_cak", "${LAB_FALLBACK_CAK_128_HEX}"),
        ("fallback_ckn", "${LAB_FALLBACK_CKN_HEX}"),
        ("priority", "256"),
        ("priority", "-1"),
        ("priority", 1),
        ("priority", "01"),
        ("rekey_period", "4294967296"),
        ("rekey_period", True),
        ("replay_window", "1"),
        ("enable_replay_protect", "TRUE"),
        ("send_sci", True),
        ("cipher_suite", "aes128"),
        ("policy", "invalid"),
        ("other", "extra"),
    ],
)
def test_reject_invalid_credentials_and_shape_without_echo(field, value):
    text = native({**ROW, field: value})
    with pytest.raises(ConfigError) as exc:
        parse("sonic", text)
    if isinstance(value, str) and len(value) > 7:
        assert value not in str(exc.value)
    assert not check_device("sonic", text).candidate.round_trip


def test_binding_resolution_and_explicit_encryption_warning():
    report = check_device("sonic", native({**ROW, "policy": "integrity_only"}, "BLUE")).candidate
    assert report.round_trip
    assert [r.code for r in report.unresolved] == ["interface-macsec-policy"]
    assert "macsec-authentication-only-review-required" in report.issues
    assert "sonic-macsec-replay-disabled-or-default-review-required" in report.issues


def test_no_cross_platform_conversion_or_implicit_template_changes():
    model = parse("sonic", native(ROW))
    second = parse("sonic", native({**ROW, "priority": "1"}))
    with pytest.raises(ConfigError):
        merge(model, second)
    assert merge(model, model) == model
    for platform in ["ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos", "vyos"]:
        with pytest.raises(ConfigError):
            translate(platform, model)
    row = model[ROOT]["sonic-macsec-profile"][0]
    row["primary-cak"] = "unsupported"
    with pytest.raises(ConfigError):
        validate(model)
