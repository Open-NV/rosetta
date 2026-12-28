"""Replay isolated VRRP evidence. These tests cannot qualify a peer election."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.eos.vrrp import invoke as eos
from lab.vyos.vrrp import bundle, probe, report
from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.references import check_references

ROOT = Path(__file__).resolve().parents[2]
EOS = ROOT / "fixtures/captures/eos/vrrp"
VYOS = ROOT / "fixtures/captures/vyos/vrrp"
PHASES = ("active", "disabled", "restored")


def read(path):
    return json.loads(path.read_text("ascii"))


def roundtrip(profile, text, expected):
    actual = parse(profile, text)
    assert actual == expected
    assert not check_references(actual)
    assert parse(profile, translate(profile, actual)) == expected


@pytest.mark.parametrize("number", (1, 2, 3))
def test_eos_gateway_evidence(number):
    record = read(EOS / f"trial-{number}.json")
    assert record["matched"] is eos.complete(record) is (number == 3)
    assert record["candidate_sha256"] == hashlib.sha256(eos.CANDIDATE.read_bytes()).hexdigest()
    assert list(record["checks"]) == list(PHASES)
    for phase in PHASES:
        state = record["checks"][phase]
        disabled = phase == "disabled"
        assert state["role"] == ("unknown" if number != 3 else "no-row" if disabled else "master")
        text = (EOS / f"{phase}.cfg").read_text()
        assert state["readback"] == text.splitlines()
        assert (state["direct_before"], state["virtual"], state["direct_after"]) == (
            2,
            0 if disabled else 2,
            2,
        )
        expected = read(EOS / ("disabled.json" if disabled else "active.json"))
        roundtrip("eos", text, expected)
        candidate = eos.CANDIDATE.read_text()
        if disabled:
            candidate = candidate.replace(
                "interface Ethernet2", "   vrrp 42 disabled\ninterface Ethernet2"
            )
        roundtrip("eos", candidate, expected)


@pytest.mark.parametrize(
    "fault",
    [
        "vip",
        "priority",
        "role",
        "header",
        "extra",
        "missing",
        "reparent",
        "repeated",
        "counter",
        "delivery",
        "control",
        "digest",
        "network",
        "peer",
        "order",
    ],
)
def test_eos_never_passes_incomplete_or_ambiguous_phases(fault):
    record = read(EOS / "trial-3.json")
    checks = record["checks"]
    row = checks["active"]["role_cells"][1]
    readback = checks["disabled"]["readback"]
    if fault == "vip":
        row[-1] = "192.0.2.101"
    if fault == "priority":
        row[4] = "121"
    if fault == "role":
        row[6] = "backup"
    if fault == "header":
        checks["disabled"]["role_cells"].clear()
    if fault == "extra":
        checks["disabled"]["role_cells"].append(row)
    if fault == "missing":
        readback.remove("   vrrp 42 disabled")
    if fault == "reparent":
        readback.append(readback.pop(5))
    if fault == "repeated":
        readback.insert(5, readback[5])
    if fault == "counter":
        checks["disabled"]["virtual"] = False
    if fault == "delivery":
        checks["disabled"]["virtual"] = 1
    if fault == "control":
        checks["restored"]["direct_after"] = 0
    if fault == "digest":
        record["candidate_sha256"] = "0" * 64
    if fault == "network":
        record["network_mode"] = "bridge"
    if fault == "peer":
        record["tests_peer_election"] = True
    if fault == "order":
        checks["active"] = checks.pop("active")
    assert not eos.complete(record)


def test_eos_scrubber_and_control_counts():
    header = "Interface Family ID Ver Pri Time State Owner Local Router Address VIP\n"
    row = "Et1 v4 42 2 120 1.0 Master present withheld 192.0.2.100\n"
    assert eos.role(eos.selected_rows(header + row)) == "master"
    assert "withheld" not in str(eos.selected_rows(header + row))
    for text in (
        "",
        row,
        header * 2,
        header + row * 2,
        header + row + "unexpected",
        header + row.replace("Et1", "Et11"),
    ):
        assert eos.role(eos.selected_rows(text)) == "unknown"
    success = "2 packets transmitted, 2 received, 0% packet loss\n"
    assert eos.replies(0, success) == 2
    with pytest.raises(eos.Failure):
        eos.replies(1, success)
    with pytest.raises(eos.Failure):
        eos.replies(0, success * 2)


def test_vyos_unknown_interface_is_an_unresolved_dependency():
    text = "\n".join(line for line in probe.CANDIDATE.splitlines() if "high-availability" in line)
    text += "\nset high-availability vrrp group GATE track interface eth7\n"
    assert {x.code for x in check_references(parse("vyos", text))} == {
        "vrrp-group-interface",
        "vrrp-track-interface",
    }
    for key, bad in [
        ("vrid 42", "vrid 256"),
        ("priority 120", "priority 255"),
        ("vrid 42", "vrid 0"),
    ]:
        with pytest.raises(ConfigError):
            parse("vyos", text.replace(key, bad))


def synthetic_events(digest):
    lines = ["start " + digest, "login", "shell", "verified", "started"]
    for phase in PHASES:
        masks = probe.encode_readback(probe.lines_for(phase), phase)
        lines.append(f"readback {phase} {masks}")
        lines.append(f"result {phase} " + ("0 3 0 3" if phase == "disabled" else "1 3 3 3"))
    return "\n".join(lines + ["pass"]) + "\n"


def test_guest_event_contract_and_early_failure():
    assert probe.PHASES == PHASES
    digest = hashlib.sha256(bundle.archive()).hexdigest()
    events = synthetic_events(digest)
    trial, readbacks = report.decode(events, digest, 0)
    assert trial["status"] == "pass" and list(readbacks) == list(PHASES)
    old = read(VYOS / "trial-1.json")
    assert old["reason"] == "preflight" and not old["checks"]
    assert old["probe_sha256"] != digest
    for bad in (
        events.replace(digest, "1" * 64),
        events.replace("started\n", ""),
        events.replace("shell\n", "shell\nshell\n"),
        events.replace("result active", "result disabled"),
        events.replace("0 3 0 3", "1 3 0 3"),
        events.replace("0 3 0 3", "0 3 1 3"),
        events.replace("1 3 3 3", "1 3 3 2"),
        events.replace("1 3 3 3", "1 3 3 4"),
        events.replace("pass", "fail cleanup"),
        events + "pass\n",
    ):
        with pytest.raises(ValueError):
            report.decode(bad, digest, 0)
    with pytest.raises(ValueError):
        report.decode(events, digest, 1)


def test_reject_extraneous_guest_fields_and_invalid_quoting():
    lines = probe.lines_for("active")
    for extra in (
        probe.DISABLE,
        lines[0],
        lines[0].replace("eth0", "eth4"),
        "set high-availability vrrp group BAD peer-address 192.0.2.8",
    ):
        with pytest.raises(probe.Failed):
            probe.encode_readback([*lines, extra], "active")
    for masks in ["", "0,0", "0,0,0,0,0,128", "0,0,0,0,0,01", "0,0,0,0,0,0,0"]:
        with pytest.raises(ValueError):
            report.decode_readback(masks, "active")


def test_replay_vyos_gateway_commits_ownership_and_delivery():
    record = read(VYOS / "trial-2.json")
    digest = hashlib.sha256(bundle.archive()).hexdigest()
    assert record["probe_sha256"] == digest
    assert record["candidate_sha256"] == hashlib.sha256(probe.CANDIDATE.encode("ascii")).hexdigest()
    assert record["iso_sha256"] == report.DIGEST
    assert record["minisign_verified"] is True
    assert record["tests_peer_election"] is False
    assert record["status"] == "pass"
    events = ["start " + digest, "login", "shell", "verified", "started"]
    for phase, state in zip(PHASES, record["checks"], strict=True):
        disabled = phase == "disabled"
        assert state["phase"] == phase and state["sent_per_path"] == 3
        assert state["eth0_has_virtual_address"] is (not disabled)
        assert [state[key] for key in ("direct_before", "virtual", "direct_after")] == [
            3,
            0 if disabled else 3,
            3,
        ]
        text = (VYOS / f"{phase}.set").read_text()
        masks = probe.encode_readback(text.splitlines(), phase)
        assert report.decode_readback(masks, phase) == text
        expected = read(VYOS / ("disabled.json" if disabled else "active.json"))
        roundtrip("vyos", text, expected)
        roundtrip("vyos", "\n".join(probe.lines_for(phase)) + "\n", expected)
        events += [
            f"readback {phase} {masks}",
            f"result {phase} {int(not disabled)} 3 {state['virtual']} 3",
        ]
    replay, readbacks = report.decode("\n".join(events + ["pass"]), digest, 0)
    assert readbacks["active"] == readbacks["restored"]
    assert replay == {k: v for k, v in record.items() if k != "capture_time_utc"}
