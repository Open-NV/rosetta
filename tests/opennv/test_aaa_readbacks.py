"""Replay actual endpoint observations independently of documentation examples."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import get_case_set
from lab.eos.campaign.validate_report import validate_report
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.vyos_paths import require_valid

WORK = Path(__file__).parents[2]
CAPTURES = WORK / "fixtures/captures"


def test_eos_aaa_actual_readback_and_order():
    path = CAPTURES / "eos/aaa/trial-1.json"
    assert len(validate_report(path)) == 6
    report = json.loads(path.read_text())
    assert report["case_set_id"] == "eos-aaa-v1"
    assert report["overall_status"] == "passed"
    assert report["network_mode"] == "none"
    assert report["raw_cli_output_retained"] is False
    _, cases, _ = get_case_set(report["case_set_id"])
    groups = []
    for stage, plan in zip(report["cases"], cases, strict=True):
        assert stage["id"] == plan["id"]
        assert stage["status"] == "passed"
        assert stage["cli_status"] == "accepted" and not stage["missing"]
        assert stage["readback"] == plan["expected"]
        native = "\n".join(stage["readback"]) + "\n"
        model = parse("eos", native)
        assert parse("eos", translate("eos", model)) == model
        if stage["id"].endswith("-order"):
            groups.append(native)
    # The final checkpoint for each protocol contains all its host declarations.
    # Combining those two independent checks here is an offline regression.
    doc = parse("eos", "".join(groups))
    endpoints = doc[ROOT]["aaa-servers"]["eos-endpoints"]
    assert len(endpoints["eos-host"]) == 5
    tacacs, radius = endpoints["eos-group"]
    assert [(r["address"], r.get("port")) for r in tacacs["eos-member"]] == [
        ("192.0.2.52", 5049),
        ("192.0.2.51", None),
        ("192.0.2.51", 6049),
    ]
    assert [
        (r["address"], r.get("auth-port"), r.get("accounting-port")) for r in radius["eos-member"]
    ] == [("192.0.2.62", 2812, 2813), ("192.0.2.61", None, None)]
    text = translate("eos", doc)
    assert parse("eos", text) == doc
    assert " key " not in text and "aaa authentication" not in text
    assert "aaa-external-credentials-review-required" in check_device("eos", text).candidate.issues


@pytest.mark.parametrize("platform", ["ios", "iosxe", "iosxe_sdwan"])
def test_explicit_global_declaration_cannot_collapse_to_group_only(platform):
    text = "tacacs-server host 192.0.2.41\naaa group server tacacs+ LAB\n server 192.0.2.41\n"
    with pytest.raises(ConfigError):
        parse(platform, text)


@pytest.mark.parametrize("platform", ["eos", "nxos", "ios", "iosxe", "iosxe_sdwan"])
def test_private_radius_does_not_silently_become_global(platform):
    text = (
        "radius-server host 192.0.2.51 auth-port 1812\n"
        "aaa group server radius LAB\n server-private 192.0.2.51 auth-port 2812\n"
    )
    with pytest.raises(ConfigError):
        parse(platform, text)


def test_nxos_tacacs_activation_requires_explicit_native_command():
    host = "tacacs-server host 192.0.2.21\n"
    review = "nxos-tacacs-feature-review-required"
    assert review in check_device("nxos", host).candidate.issues
    report = check_device("nxos", "feature tacacs+\n" + host)
    assert review not in report.candidate.issues
    assert "aaa-external-credentials-review-required" in report.candidate.issues


@pytest.mark.parametrize(
    ("phase", "plan", "count"), [("aaa", "candidate.set", 7), ("aaa-radius", "radius.set", 11)]
)
def test_vyos_scoped_login_evidence(phase, plan, count):
    directory = CAPTURES / "vyos" / phase
    candidate = (directory / "candidate.set").read_bytes()
    observed = (directory / "running-readback.set").read_text()
    evidence = json.loads((directory / "provenance.json").read_text())
    assert candidate == (WORK / "lab/vyos/aaa" / plan).read_bytes()
    assert evidence["phase"] == phase
    assert hashlib.sha256(candidate).hexdigest() == evidence["candidate_sha256"]
    assert (
        evidence["iso_sha256"] == "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
    )
    assert evidence["endpoint_key_values_recorded"] is False
    assert evidence["login_attempted"] is False
    assert len(require_valid(observed).commands) == evidence["readback_statement_count"] == count
    assert sorted(candidate.decode().splitlines()) == sorted(observed.splitlines())
    assert all(word not in observed for word in (" key ", "secret", "password", "user "))
    model = parse("vyos", observed)
    assert parse("vyos", translate("vyos", model)) == model
    result = check_device("vyos", candidate.decode(), readback=observed)
    assert result.comparison == "identical"
    assert not result.passed_offline_checks
    assert not result.candidate.unresolved
    assert set(result.candidate.issues) == {
        "aaa-access-review-required",
        "vyos-aaa-external-keys-required",
    }


@pytest.mark.parametrize("name", ["aaa", "mlag"])
def test_eos_campaign_binds_report_to_verified_archive_and_plan(name):
    folder = CAPTURES / "eos" / name
    provenance = json.loads((folder / "provenance.json").read_text())
    trial = (folder / "trial-1.json").read_bytes()
    report = json.loads(trial)
    assert provenance["report_sha256"] == hashlib.sha256(trial).hexdigest()
    assert provenance["captured_utc"] == report["captured_utc"]
    assert provenance["case_set_id"] == report["case_set_id"] == f"eos-{name}-v1"
    assert provenance["network_mode"] == report["network_mode"] == "none"
    manifest = (WORK / "lab/eos/campaign" / f"{name}-v1.json").read_bytes()
    assert provenance["case_set_sha256"] == hashlib.sha256(manifest).hexdigest()
    archive = json.loads((folder.parent / "provenance.json").read_text())
    assert provenance["archive_checksum_verified"] is True
    assert (
        provenance["archive_filename"]
        == archive["archive_filename"]
        == "cEOSarm-lab-4.35.8M.tar.xz"
    )
    assert provenance["archive_sha512"] == archive["archive_sha512"]
    assert provenance["tag"] == "opennv-rosetta-eos:4.35.8M"
    if name == "mlag":
        assert (
            provenance["runner_sha256"]["lab/eos/campaign/mlag-v1.json"]
            == provenance["case_set_sha256"]
        )
