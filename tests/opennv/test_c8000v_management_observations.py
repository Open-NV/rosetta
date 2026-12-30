"""Regression tests from the isolated Catalyst 8000V management trial."""

import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

import pytest

from lab.c8000v import management_report as report
from opennv_rosetta import ROOT, check_device, parse, translate
from opennv_rosetta.capture_plan import parse_capture_plan, render_capture_plan

FOLDER = Path(__file__).resolve().parents[2] / "fixtures/captures/iosxe/c8000v-management/trial-1"
SOURCE = FOLDER / "projection.txt"
NATIVE = (FOLDER / "selected.cfg").read_text()


def test_new_management_settings_and_negative_evidence():
    meta = json.loads((FOLDER / "provenance.json").read_text())
    assert meta["runner_sha256"]["lab/c8000v/management.psv"] == report.PLAN_SHA256
    for name, digest in meta["artifact_sha256"].items():
        assert sha256((FOLDER / name).read_bytes()).hexdigest() == digest
    assert not any(
        meta[flag]
        for flag in ("managed_tested", "peer_tested", "forwarding_tested", "persistence_tested")
    )
    results, epc = report.replay(SOURCE)
    grades = {key: value["grade"] for key, value in results.items()}
    assert grades == meta["command_results"]["by_id"]
    assert Counter(grades.values()) == {"input": 17, "alias": 1, "rejected": 3}
    assert grades["notice"] == "alias"
    assert {
        key
        for key, row in results.items()
        if row["diagnostic"] == "invalid" and row["grade"] == "rejected"
    } == {"gnxi", "server", "port"}
    assert report.selected(SOURCE) == NATIVE and "gnxi" not in NATIVE
    assert epc == meta["epc"]
    assert epc["cleanup"] == "accepted"
    assert all(row["status"] == "accepted" and not row["confirmed"] for row in epc["commands"])
    assert (
        epc["first"]
        == epc["second"]
        == {"parameters": ["absent"] * 3, "diagnostic": False, "other": 0}
    )
    assert report.capture_parameters(SOURCE) is None
    text = (FOLDER / "epc-setup.txt").read_text()
    assert text.splitlines() == list(report.SETUP)
    setup = parse_capture_plan("iosxe", text)
    assert setup["capture"]["interface"] == "GigabitEthernet1"
    assert parse_capture_plan("iosxe", render_capture_plan("iosxe", setup)) == setup


def test_observed_management_scopes_and_access_warnings():
    model = parse("iosxe", NATIVE)
    assert parse("iosxe", translate("iosxe", model)) == model
    dev = model[ROOT]
    assert dev["system"]["config"]["motd-banner"] == "ROSETTA LAB ACCESS"
    assert dev["system"]["config"]["name-server"] == ["192.0.2.53"]
    assert dev["dns"]["server-enabled"] is True
    assert dev["dns"]["dns-host-map"][0]["address"] == "192.0.2.80"
    assert dev["file-services"]["scp-server-enabled"] is True
    assert dev["local-access"]["account-privilege"] == [{"name": "LAB-OP", "privilege": 5}]
    (applet,) = dev["eem-applet"]
    assert applet["manual"] is True and "pattern" not in applet
    assert applet["eem-notification"] == [{"label": "1.0", "message": "ROSETTA lab notice"}]
    (sub,) = dev["telemetry"]["subscription"]
    assert "gnmi" not in dev["telemetry"]
    assert sub == {
        "id": 101,
        "encoding": "encode-kvgpb",
        "filter": "/interfaces/interface",
        "source-address": "192.0.2.1",
        "stream": "yang-push",
        "period-centiseconds": 10000,
        "receiver": {"address": "192.0.2.70", "port": 57500, "protocol": "grpc-tcp"},
    }
    checked = check_device("iosxe", NATIVE, readback=NATIVE)
    assert not checked.passed_offline_checks
    assert {
        "incomplete-account-metadata",
        "eem-manual-activation-and-notification-review-required",
        "dns-listener-and-client-scope-review-required",
        "file-service-exposure-and-authorization-review-required",
        "telemetry-transport-authentication-and-access-review-required",
    } <= set(checked.candidate.issues)


@pytest.mark.parametrize(
    "old,new",
    [
        ("@ROSETTA LAB ACCESS@", "@ROSETTA GUEST ACCESS@"),
        ("privilege 5", "privilege 4"),
        ("ip scp server enable", "no ip scp server enable"),
        ("ip dns server", "no ip dns server"),
        ("ROSETTA lab notice", "ROSETTA alternate notice"),
        ("periodic 10000", "periodic 5000"),
        ("192.0.2.70", "192.0.2.71"),
    ],
)
def test_management_drift_is_visible(old, new):
    equivalent = NATIVE.replace("^C", "@")
    assert parse("iosxe", equivalent) == parse("iosxe", NATIVE)
    assert parse("iosxe", equivalent.replace(old, new)) != parse("iosxe", NATIVE)
