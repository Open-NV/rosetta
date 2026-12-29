"""Separate autonomous IOS XE and managed SD-WAN UTD threat policy tests."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.utd_policy import Projection, render, validate

ROOT = Path(__file__).parents[2]


def project(platform, text):
    projection = Projection(platform)
    residual = []
    for statement in inspect(platform, text).statements:
        if not projection.consume(statement):
            residual.append(statement.command)
    return projection.data(), residual


def _case(path, case_id):
    rows = json.loads((ROOT / path).read_text())
    return next(row["native"] for row in rows if row["id"] == case_id)


def test_autonomous_ips_candidate_matches_vendor_hierarchy_and_round_trips():
    native = _case("fixtures/research/iosxe.json", "iosxe-ips-protection-security")
    data, residual = project("iosxe", native)
    assert residual == []
    assert data == {
        "profile": "iosxe",
        "threat-inspection": {"mode": "protection", "policy": "security"},
    }
    assert render("iosxe", data) == native


def test_sdwan_unified_policy_profile_candidate_is_not_autonomous_policy():
    native = _case("fixtures/research/iosxe_sdwan.json", "iosxe-sdwan-ips-unified")
    data, residual = project("iosxe_sdwan", native)
    assert residual == []
    assert data == {
        "profile": "iosxe_sdwan",
        "inspection-profile": [{"name": "LAB-BRANCH"}],
    }
    assert render("iosxe_sdwan", data) == native


def test_managed_policy_scope_and_multiple_profile_references():
    text = """utd engine standard unified-policy
 policy BRANCH-IN
  threat-inspection profile IPS-IN
 policy BRANCH-OUT
  threat-inspection profile IPS-OUT
"""
    data, residual = project("iosxe_sdwan", text)
    assert residual == []
    assert data["unified-policy"] == [
        {"policy-name": "BRANCH-IN", "threat-inspection-profile": "IPS-IN"},
        {"policy-name": "BRANCH-OUT", "threat-inspection-profile": "IPS-OUT"},
    ]
    assert project("iosxe_sdwan", render("iosxe_sdwan", data))[0] == data


@pytest.mark.parametrize("mode", ["detection", "protection"])
def test_autonomous_detect_and_protect_variants(mode):
    text = f"utd engine standard\n threat-inspection\n  threat {mode}\n  policy security\n"
    data, residual = project("iosxe", text)
    assert residual == []
    assert data["threat-inspection"] == {"mode": mode, "policy": "security"}


def test_empty_projection_returns_none_and_unrelated_global_scope_is_left_alone():
    assert Projection("iosxe").data() is None
    assert project("iosxe", "hostname ROUTER\n") == (None, ["hostname ROUTER"])
    text = "utd engine standard\n threat-inspection\n  threat protection\n  policy security\n"
    combined = text + "utd\n all-interfaces\n engine standard\n"
    data, residual = project("iosxe", combined)
    assert data["profile"] == "iosxe"
    assert residual == ["utd", "all-interfaces", "engine standard"]


@pytest.mark.parametrize(
    ("platform", "native"),
    [
        ("iosxe", "utd engine standard unified-policy\n threat-inspection profile IPS\n"),
        (
            "iosxe_sdwan",
            "utd engine standard\n threat-inspection\n  threat protection\n  policy security\n",
        ),
        ("iosxe", "utd engine standard\n threat-inspection\n  policy security\n"),
        (
            "iosxe",
            "utd engine standard\n threat-inspection\n  threat protection\n  policy unknown\n",
        ),
        ("iosxe", "no utd engine standard\n"),
        ("iosxe_sdwan", "no utd engine standard unified-policy\n"),
    ],
)
def test_wrong_hierarchy_or_destructive_form_rejects(platform, native):
    with pytest.raises(ConfigError):
        project(platform, native)


def test_autonomous_policy_requires_explicit_valid_posture():
    with pytest.raises(ConfigError):
        project("iosxe", "utd engine standard\n threat-inspection\n")
    with pytest.raises(ConfigError):
        validate(
            {"profile": "iosxe", "threat-inspection": {"mode": "detection", "policy": "unknown"}}
        )


def test_managed_profile_reference_requires_a_name_and_complete_scope():
    with pytest.raises(ConfigError):
        project("iosxe_sdwan", "utd engine standard unified-policy\n")
    with pytest.raises(ConfigError):
        project(
            "iosxe_sdwan",
            "utd engine standard unified-policy\n threat-inspection profile BAD/NAME\n",
        )
    with pytest.raises(ConfigError):
        project(
            "iosxe_sdwan",
            "utd engine standard unified-policy\n policy BRANCH\n  web-filter url profile WEB\n",
        )


@pytest.mark.parametrize(
    "command", ["logging syslog", "signature update occur-at daily 0 0", "threat detection extra"]
)
def test_unmodeled_autonomous_threat_inspection_options_reject(command):
    with pytest.raises(ConfigError):
        project("iosxe", f"utd engine standard\n threat-inspection\n  {command}\n")


def test_autonomous_and_managed_data_shapes_never_mix():
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxe",
                "threat-inspection": {"mode": "protection", "policy": "security"},
                "unified-policy": [{"threat-inspection-profile": "IPS"}],
            }
        )
    with pytest.raises(ConfigError):
        render(
            "iosxe_sdwan",
            {"profile": "iosxe", "threat-inspection": {"mode": "protection", "policy": "security"}},
        )


def test_managed_profile_and_named_policy_are_different_objects():
    from opennv_rosetta import ROOT as DEVICE
    from opennv_rosetta import check_device, parse, translate

    definitions = "utd engine standard unified-policy\n threat-inspection profile IPS\n  threat protection\n  policy security\n"
    attachment = " policy default\n  threat-inspection profile IPS\n"
    model = parse("iosxe_sdwan", definitions + attachment)
    block = model[DEVICE]["utd-threat-inspection"]
    assert block["inspection-profile"] == [
        {"name": "IPS", "mode": "protection", "policy": "security"}
    ]
    assert block["unified-policy"] == [
        {"policy-name": "default", "threat-inspection-profile": "IPS"}
    ]
    assert translate("iosxe_sdwan", model) == definitions + attachment
    review = check_device("iosxe_sdwan", definitions + attachment)
    assert not review.candidate.unresolved and not review.passed_offline_checks
    unresolved = check_device("iosxe_sdwan", definitions.splitlines()[0] + "\n" + attachment)
    assert [r.code for r in unresolved.candidate.unresolved] == ["utd-inspection-profile"]
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", definitions + attachment + "  threat-inspection profile BACKUP\n")
