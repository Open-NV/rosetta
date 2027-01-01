"""Recheck the switch's startup and running commands, learning and every observed copy."""

import hashlib
import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from lab.eos.campaign.run import CampaignError
from lab.eos.vlan_restart import probe
from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.cli import main
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
FOLDER = BASE / "fixtures/captures/eos/vlan-restart"
FILE = FOLDER / "observations.json"
STAGES = {"saved": "translated", "unsaved": "native-moved", "restarted": "restored"}
# Ingress tags on Ethernet6, then independent expected egress on the six ports.
TAGS = (0, 220, 221, 222, 223, 224)
SAVED = {
    "access": (4, 2, 3, 4, None, None),
    "flood_tags": (222, 0, 221, 222, None, None),
    "return": ((6, 220), (6, 221), (6, 0), (7, 223)),
}
UNSAVED = {
    "access": (5, 2, None, 4, 5, None),
    "flood_tags": (223, 0, None, 222, 223, None),
    "return": ((6, 220), (7, 221), (6, 222), (6, 0)),
}
DIFFERENCES = (
    "interfaces/interface/config/native-vlan",
    "interfaces/interface/config/trunk-allowed",
)


def trial():
    return json.loads(FILE.read_text())


def commands(snapshot):
    assert snapshot["unknown"] == 0
    return "".join(
        parent + "\n" + "".join(f" {cmd}\n" for cmd in children) + "!\n"
        for parent, children in snapshot["settings"].items()
    )


def test_one_pinned_guest_restarted_and_removed():
    result = trial()
    meta = json.loads((FOLDER / "provenance.json").read_text())
    assert meta["observations_sha256"] == hashlib.sha256(FILE.read_bytes()).hexdigest()
    assert result["complete"] is True and result["restart_observed"] is True
    assert result["traffic_matches_plan"] is True and result["copy_success_message"] is True
    assert result["before"] == {"settings": {}, "unknown": 0}
    assert list(result["phases"]) == list(STAGES)
    assert result["image"] == meta["image"] == probe.lan.IMAGE
    assert meta["network"] == "none" and meta["removed"] is True
    assert result["inputs"] == meta["inputs"]
    current = probe.inputs()
    for name, digest in result["inputs"].items():
        # Shared launchers evolve between trials. tools.runner_history verifies
        # their actual bytes at the recorded revision.
        if name in {"lab/eos/run.sh", "lab/eos/campaign/run.py"}:
            assert meta["runner_sha256"][name] == digest
        else:
            assert current[name] == digest
    assert "vlan_restart/probe.py" in (BASE / "lab/eos/run.sh").read_text()


@pytest.mark.parametrize("name", STAGES)
def test_saved_config_and_actual_port_modes(name):
    phase = trial()["phases"][name]
    baseline = json.loads((FOLDER.parent / "vlan-path/observations.json").read_text())["phases"]
    assert phase["startup"] == baseline["translated"]["repeat"]
    assert phase["running"] == phase["repeat"] == baseline[STAGES[name]]["repeat"]
    assert phase["ports"] == baseline[STAGES[name]]["ports"]
    startup = commands(phase["startup"])
    running = commands(phase["running"])
    assert startup == (FOLDER / "startup.cfg").read_text()
    assert running == (FOLDER / f"{name}.cfg").read_text()
    result = check_device("eos", running, readback=startup)
    assert result.passed_offline_checks is (name != "unsaved")
    assert result.comparison == ("different" if name == "unsaved" else "identical")
    assert result.changed_fields == (DIFFERENCES if name == "unsaved" else ())
    oc = to_openconfig(parse("eos", running), platform="eos", eos_switchports=phase["ports"])
    rendered = translate("eos", from_openconfig(oc, platform="eos"))
    assert to_openconfig(parse("eos", rendered), platform="eos") == oc


@pytest.mark.parametrize("name", STAGES)
def test_learning_is_per_vlan_and_resets_after_restart(name):
    phase = trial()["phases"][name]

    def entries(snapshot):
        assert snapshot["unmatched"] == 0
        return sorted((row["vlan"], row["role"], row["port"]) for row in snapshot["entries"])

    access = [(220, "access", 2), (221, "access", 3), (222, "access", 4), (223, "access", 5)]
    uplinks = (6, 7, 6, 6) if name == "unsaved" else (6, 6, 6, 7)
    expected = access + [(vid, "uplink", port) for vid, port in enumerate(uplinks, 220)]
    assert entries(phase["after_learning"]) == sorted(expected)
    # Removing VLAN 221 cleared only that VLAN's old uplink before the next round.
    prior = []
    if name == "unsaved":
        prior = access + [(220, "uplink", 6), (222, "uplink", 6), (223, "uplink", 7)]
    assert entries(phase["before_learning"]) == sorted(prior)


def test_unsaved_change_is_reported_without_values(monkeypatch, capsys):
    args = [
        "rosetta",
        "check-device",
        "eos",
        str(FOLDER / "unsaved.cfg"),
        "--readback",
        str(FOLDER / "startup.cfg"),
    ]
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(SystemExit) as status:
        main()
    assert status.value.code == 1
    output = capsys.readouterr().out
    assert json.loads(output)["changed_fields"] == list(DIFFERENCES)
    assert all(word not in output for word in ("Ethernet6", "LAB_", "222", "223", str(FOLDER)))


@pytest.mark.parametrize("name", STAGES)
def test_unicast_and_flooding_in_both_directions(name):
    phase = trial()["phases"][name]
    table = UNSAVED if name == "unsaved" else SAVED
    traffic = phase["traffic"]
    assert traffic["anomalies"] == 0 and traffic["sent_per_case"] == 4
    assert len(traffic["cases"]) == 16
    expected = {}
    for tag, port, flood in zip(TAGS, table["access"], table["flood_tags"], strict=True):
        learned = {} if port is None else {str(port): {"0": 4}}
        unknown = {} if flood is None else {**learned, "7": {str(flood): 4}}
        expected["unknown", 6, tag] = unknown
        expected["learned", 6, tag] = learned
    for src, (port, tag) in enumerate(table["return"], 2):
        expected["return", src, 0] = {str(port): {str(tag): 4}}
    for row in traffic["cases"]:
        assert row["received"] == expected.pop((row["kind"], row["ingress"], row["tag"]))
    assert not expected
    assert probe.matches_plan(traffic, name == "unsaved")


@pytest.mark.parametrize("fault", ["lost", "leak", "tag", "duplicate", "flood"])
def test_live_trial_rejects_incomplete_or_unexpected_delivery(fault):
    data = deepcopy(trial()["phases"]["restarted"]["traffic"])
    rows = data["cases"]
    if fault == "lost":
        rows[0]["received"]["4"]["0"] = 3
    elif fault == "leak":
        rows[4]["received"]["5"] = {"0": 1}
    elif fault == "tag":
        rows[0]["received"]["7"] = {"223": 4}
    elif fault == "duplicate":
        data["anomalies"] += 1
    else:
        rows[6]["received"]["7"] = {"222": 4}
    assert not probe.matches_plan(data, False)
    data["cases"].pop()
    with pytest.raises(CampaignError):
        probe.check_counts(data)


def test_unknown_settings_and_unrelated_addresses_remain_private():
    raw = "interface Ethernet6\n description PRIVATE\n switchport mode trunk\n"
    assert probe.startup(raw) == {
        "settings": {"interface Ethernet6": ["switchport mode trunk"]},
        "unknown": 1,
    }
    with pytest.raises(CampaignError):
        probe.startup("% unavailable")
    assert probe.learned("220 0200.0051.aa01 DYNAMIC PRIVATE\n220 0200.0051.1111 DYNAMIC Et3") == {
        "entries": [],
        "unmatched": 1,
    }
