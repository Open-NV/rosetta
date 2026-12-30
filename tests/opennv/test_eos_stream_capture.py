"""Replay selected declarations and the local subscriber's recorded observations offline."""

import json
from hashlib import sha256
from pathlib import Path

import pytest

from lab.eos.declarations import hierarchy
from lab.eos.telemetry import probe
from opennv_rosetta import parse, translate
from opennv_rosetta.model import ROOT

CAPTURES = Path(__file__).resolve().parents[2] / "fixtures/captures/eos"


def capture(name, steps, paths):
    folder = CAPTURES / name
    info = json.loads((folder / "provenance.json").read_bytes())
    files = {
        p.name: sha256(p.read_bytes()).hexdigest()
        for p in folder.iterdir()
        if p.name != "provenance.json"
    }
    assert files == info["artifact_sha256"]
    assert json.loads((folder / "commands.json").read_bytes()) == json.loads(json.dumps(steps))
    report = json.loads((folder / "observations.json").read_bytes())
    assert report["baseline"] == {"paths": [], "other": 0} and report["complete"]
    assert report["phases"].keys() == steps.keys()
    for phase, data in report["phases"].items():
        one, two = data["first"], data["second"]
        assert one["other"] == two["other"] == 0
        assert one["paths"] == two["paths"]
        native = probe.checked_lines(two, paths)
        path = folder / (phase + ".cfg")
        if not native:
            assert not path.exists()
            continue
        assert path.read_text() == native
        model = parse("eos", native)
        assert parse("eos", translate("eos", model)) == model
    return report


def test_openconfig_client_and_running_config_are_distinct_evidence():
    report = capture("telemetry", probe.STEPS, probe.PATHS)
    assert report["plan_sha256"] == probe.signature() and report["account_removed"]
    assert report["streams"] == [
        {"branch": "state", "mode": "change", "events": ["invalid-sync"]},
        {"branch": "config", "mode": "change", "events": ["initial", "changed", "restored"]},
        {"branch": "config", "mode": "sample", "events": ["initial", "DeadlineExceeded"]},
    ]
    phases = report["phases"]
    assert phases["files"]["steps"] == [["diagnostic", 1]]
    assert not phases["files"]["second"]["paths"]
    assert phases["provider"]["first"]["service"]["enabled"] == "no"
    assert phases["restored"]["second"] == phases["provider"]["second"]
    for k in ("initial", "provider", "changed", "restored"):
        assert all(result == "prompt" for result, _ in phases[k]["steps"])
        native = probe.checked_lines(phases[k]["second"])
        dev = parse("eos", native)[ROOT]
        api = dev["telemetry"]["eos-gnmi"]
        assert api["grpc-transport"] == [{"name": "LABSTREAM", "port": 16030}]
        assert api.get("provider-eos-native") is (None if k == "initial" else True)
        if k != "initial":
            assert phases[k]["second"]["service"] == {
                "enabled": "yes",
                "servers": [[16030, "default"]],
            }
        (entry,) = dev["interfaces"]["interface"]
        assert entry["name"] == "Loopback110"
        assert entry["config"]["description"] == (
            "ROSETTA-CHANGED" if k == "changed" else "ROSETTA-INITIAL"
        )


def test_nested_selection_does_not_leak_or_promote_unknown_values():
    raw = "management package\n   repository LAB-EXT\n      url private-value\n      description ROSETTA\nend\n"
    view = probe.project(raw, hierarchy.PATHS)
    assert view["other"] == 1 and "private-value" not in json.dumps(view)
    assert probe.checked_lines(view, hierarchy.PATHS).endswith("      description ROSETTA\n")
    with pytest.raises(ValueError):
        probe.checked_lines({"paths": view["paths"][1:]}, hierarchy.PATHS)


def test_repository_scope_and_unresolved_flash_target():
    report = capture("hierarchy", hierarchy.STEPS, hierarchy.PATHS)
    phases = report["phases"]
    for key in ("file", "file-short", "flash"):
        assert phases[key]["steps"] == [["diagnostic", 1]]
        assert phases[key]["second"] == report["baseline"]
    for key in ("repository", "flash-short"):
        assert phases[key]["steps"] == [["mode", 1]]
    assert phases["flash-short"]["second"]["paths"][-1] == [probe.FILES, "nfs flash:"]
    for key in ("type-url", "yum"):
        assert phases[key]["steps"] == [["diagnostic", 2]]
        assert phases[key]["second"] == phases["endpoint"]["second"]
    assert report["help"][hierarchy.REPO]["type"] == ["yum"]
    assert phases["description"]["steps"] == phases["endpoint"]["steps"] == [["prompt", 2]]
    data = parse("eos", probe.checked_lines(phases["endpoint"]["second"], hierarchy.PATHS))[ROOT]
    assert data["eos-packages"]["repository"] == [
        {"name": "LAB-EXT", "syntax": "nested", "url": hierarchy.URL, "description": "ROSETTA"}
    ]
    assert data["eos-file-systems"]["nfs"] == {"flash": {"directory-reference": "unresolved"}}


def test_yum_change_is_reversible_and_keeps_the_flash_scope():
    report = capture("repo-update", hierarchy.UPDATES, hierarchy.PATHS)
    phases = report["phases"]
    assert phases["description"]["second"] == phases["restored"]["second"]
    assert phases["alternate"]["second"] == phases["reset-label"]["second"]
    assert phases["flash-help"]["steps"] == [["mode", 1]]
    for key, record in phases.items():
        if key == "flash-help":
            continue
        assert record["steps"] == [["prompt", 2]]
        model = parse("eos", probe.checked_lines(record["second"], hierarchy.PATHS))[ROOT]
        assert model["eos-file-systems"]["nfs"] == {"flash": {"directory-reference": "unresolved"}}
        expected = {"name": "LAB-EXT", "syntax": "nested", "type": "yum"}
        if key != "format":
            expected["url"] = (
                "https://repo.example.invalid:8443/eos/staging/"
                if key in {"alternate", "label", "reset-label"}
                else hierarchy.URL
            )
        if key not in {"format", "endpoint"}:
            expected["description"] = "ROSETTA staging" if key == "label" else "ROSETTA"
        assert model["eos-packages"]["repository"] == [expected]
