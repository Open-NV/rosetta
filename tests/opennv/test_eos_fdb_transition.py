"""Offline checks for the fixed cEOS access/trunk FDB transition report."""

import hashlib
import struct
from copy import deepcopy

import pytest

from lab.eos.apis.probe import signature
from lab.eos.fdb.context import frames, probe
from lab.eos.fdb.context.verify_report import validate_report

CONFIG = """vlan 100
vlan 101
vlan 999
interface Ethernet2
 switchport mode access
 switchport access vlan 100
interface Ethernet3
 switchport mode access
 switchport access vlan 100
interface Ethernet4
 switchport mode trunk
 switchport trunk native vlan 999
 switchport trunk allowed vlan 100,999
interface Ethernet5
 switchport mode access
 switchport access vlan 101
"""


def measurement(phase):
    return {
        "sent_per_destination": probe.COUNT,
        "unexpected": 0,
        "received": probe.expected_counts(phase),
    }


def table(phase):
    port = {"access-pinned": "Et3", "trunk-pinned": "Et4"}.get(phase)
    raw = "" if not port else f"100 0200.0000.0010 STATIC {port}\n"
    return probe.table(raw)


@pytest.mark.parametrize(
    "phase", ["baseline", "access-pinned", "access-removed", "trunk-pinned", "trunk-removed"]
)
def test_expected_synthetic_transition(phase):
    fdb = table(phase)
    frames = measurement(phase)
    if phase in {"access-pinned", "trunk-pinned"}:
        target = "Ethernet3" if phase == "access-pinned" else "Ethernet4"
        raw = CONFIG + f"mac address-table static 0200.0000.0010 vlan 100 interface {target}\n"
    else:
        raw = CONFIG
    projection = probe.project(raw)
    probe.check_phase(phase, projection, fdb, frames)


def test_unknown_switchport_settings_fail_closed_in_projection():
    raw = CONFIG.replace(
        " switchport mode access\n", " switchport mode access\n switchport access vlan 102\n", 1
    )
    projection = probe.project(raw)
    assert projection["unexpected"] == 1


def test_unrecognized_static_table_destination_is_not_treated_as_absent():
    actual = probe.table("100 0200.0000.0010 STATIC Et9\n")
    assert actual == {"matches": 1, "ports": ["unsupported"]}
    with pytest.raises(probe.CampaignError):
        probe.check_phase(
            "trunk-pinned", probe.project(CONFIG), actual, measurement("trunk-pinned")
        )


def test_frame_report_requires_exact_endpoint_and_vlan_counter_shape():
    valid = measurement("trunk-pinned")
    assert probe.validate_measurement(valid) == valid
    bad = deepcopy(valid)
    bad["received"]["target"]["labsw4"]["vlan100"] = True
    with pytest.raises(ValueError):
        probe.validate_measurement(bad)
    bad = deepcopy(valid)
    del bad["received"]["target"]["labsw5"]
    with pytest.raises(ValueError):
        probe.validate_measurement(bad)


def test_frame_builder_sets_only_tagged_vlan_100_when_requested():
    marker = b"fixed-marker"
    untagged = frames._frame(frames.TARGET, marker, 0, False)
    tagged = frames._frame(frames.TARGET, marker, 0, True)
    assert untagged[12:14] == frames.ETHERTYPE.to_bytes(2, "big")
    assert tagged[12:16] == b"\x81\x00\x00\x64"
    assert tagged[16:18] == frames.ETHERTYPE.to_bytes(2, "big")


def test_sanitized_report_verifier_checks_plan_worker_and_each_transition():
    report = {
        "plan_sha256": signature(probe.PHASES),
        "worker_sha256": hashlib.sha256(probe.WORKER.read_bytes()).hexdigest(),
        "complete": True,
        "preflight": True,
        "phases": {},
    }
    for phase in probe.PHASES:
        if phase in {"access-pinned", "trunk-pinned"}:
            target = "Ethernet3" if phase == "access-pinned" else "Ethernet4"
            raw = CONFIG + f"mac address-table static 0200.0000.0010 vlan 100 interface {target}\n"
        else:
            raw = CONFIG
        report["phases"][phase] = {
            "commands": [["accepted"]],
            **{
                name: {
                    "config": probe.project(raw),
                    "table": table(phase),
                    "frames": measurement(phase),
                }
                for name in ("first", "repeat")
            },
        }
    assert validate_report(report, probe.WORKER) is report
    bad = deepcopy(report)
    bad["phases"]["trunk-pinned"]["repeat"]["frames"]["received"]["target"]["labsw4"]["vlan100"] = 0
    with pytest.raises(probe.CampaignError):
        validate_report(bad, probe.WORKER)


@pytest.mark.parametrize(
    "header", ["vlan 100-101,999", "vlan 100,101\nvlan 999", "vlan 100-101\nvlan 999"]
)
def test_collapsed_eos_vlan_and_default_access(header):
    output = (
        header
        + "\ninterface Ethernet2"
        + CONFIG.split("interface Ethernet2")[1].replace(" switchport mode access\n", "")
    )
    result = probe.project(output)
    assert result["lines"].count("   switchport access vlan 100") == 2
    probe.check_phase("baseline", result, table("baseline"), measurement("baseline"))


@pytest.mark.parametrize(
    "before,after",
    [
        ("interface Ethernet2", "interface Ethernet6"),
        ("vlan 100", "vlan 100-101"),
        ("vlan 101", "vlan 102"),
        ("switchport mode trunk", "switchport mode access"),
        (" switchport access vlan 100", " switchport access vlan 101"),
        ("interface Ethernet3", "interface Ethernet3\n no switchport"),
        ("interface Ethernet3", "interface Ethernet3\n switchport access vlan 100"),
    ],
)
def test_scope_and_vlan_rejections(before, after):
    with pytest.raises(probe.CampaignError):
        probe.check_phase(
            "baseline",
            probe.project(CONFIG.replace(before, after, 1)),
            table("baseline"),
            measurement("baseline"),
        )


def test_packet_offload_preserves_wrong_tag_and_does_not_collapse_qinq():
    raw = frames._frame(frames.TARGET, b"test", 1, False)
    tagged = frames._frame(frames.TARGET, b"test", 1, True)

    def aux(tag, tpid=0x8100):
        return [(263, 8, struct.pack("=IIIHHHH", 80, 0, 0, 0, 0, tag, tpid))]

    assert frames.classify(raw, []) == (raw, "untagged")
    assert frames.classify(tagged, []) == frames.classify(raw, aux(100)) == (raw, "vlan100")
    assert frames.classify(raw, aux(101)) == (raw, "other_tagged")
    assert frames.classify(raw, aux(100, 0x88A8)) == (raw, "other_tagged")
    assert frames.classify(tagged, aux(100))[0] != raw


def test_table_accepts_full_port_and_detects_extra_destination():
    raw = "* 100 0200.0000.0010 STATIC Ethernet3 0 -"
    assert probe.table(raw) == table("access-pinned")
    assert probe.table(raw + ",Et4")["ports"] == ["unsupported"]


def test_research_inputs_match_the_guest_plan_and_preserve_the_original_mac():
    import json
    from pathlib import Path

    from opennv_rosetta import check_device

    rows = json.loads(
        (Path(__file__).resolve().parents[2] / "fixtures/research/eos.json").read_bytes()
    )
    examples = {r["id"]: r["native"] for r in rows}
    assert examples["eos-static-fdb-entry"].strip() == probe.STATIC_ACCESS[1]
    for phase in ("baseline", "access-pinned", "trunk-pinned"):
        native = examples["eos-static-fdb-context-" + phase]
        planned = probe.BASELINE + (probe.PHASES[phase] if phase != "baseline" else ())
        assert [line.strip() for line in native.splitlines() if line != "!"] == [
            line for _, line in planned if line != "exit"
        ]
        assert check_device("eos", native).passed_offline_checks
        projection = probe.project(native)
        probe.check_phase(phase, projection, table(phase), measurement(phase))
        selected = native.replace(" switchport\n", "").replace(" switchport mode access\n", "")
        check = check_device("eos", selected)
        assert check.candidate.round_trip
        if phase != "baseline":
            assert check.candidate.issues == ("eos-fdb-port-state-unverified",)


def test_recording_replays_both_samples_per_stage_and_preserves_omissions():
    import json
    from pathlib import Path

    from opennv_rosetta import check_device

    trial = Path(__file__).resolve().parents[2] / "fixtures/captures/eos/fdb/context/trial-1"
    raw = (trial / "observations.json").read_bytes()
    info = json.loads((trial / "provenance.json").read_bytes())
    assert info["removed"] and info["exit_code"] == 0
    assert info["artifact_sha256"] == {"observations.json": hashlib.sha256(raw).hexdigest()}
    observed = validate_report(json.loads(raw), probe.WORKER)
    for name, phase in observed["phases"].items():
        for attempt in ("first", "repeat"):
            state = phase[attempt]
            lines = state["config"]["lines"]
            assert lines[0] == "vlan 100-101,999"
            assert "   switchport mode access" not in lines
            assert "   switchport" not in lines
            check = check_device("eos", "\n".join(lines) + "\n")
            assert check.candidate.round_trip
            assert check.candidate.issues == (
                ("eos-fdb-port-state-unverified",) if name.endswith("-pinned") else ()
            )
            for destination in ("control", "target"):
                assert not any(state["frames"]["received"][destination]["labsw5"].values())
