"""Offline checks for the second-port IOS XE receiver, state controls and rollback."""

import hashlib
import json
import struct
from datetime import datetime
from pathlib import Path

import pytest

from lab.c8000v import alert_peer as peer
from lab.c8000v.replay_edge import verify as verify_edge
from lab.c8000v.rip_peer import checksum, datagram

KEY = b"fixture"
LINK = b"<187>124: %LINK-3-UPDOWN: Interface GigabitEthernet1, changed state to down"
LINE = b"<189>125: %LINEPROTO-5-UPDOWN: Line protocol on Interface GigabitEthernet1, changed state to up"


def frame(proto, data):
    return peer.ETHERNET + datagram(peer.ADDRESSES[:4], peer.ADDRESSES[4:], proto, data, 255, 1)


def udp(data, destination=514):
    header = struct.pack("!HHHH", 49153, destination, len(data) + 8, 0)
    check = checksum(peer.ADDRESSES + b"\0\x11" + header[4:6] + header + data)
    return frame(17, header[:6] + struct.pack("!H", check or 65535) + data)


def trap(direction):
    def item(tag, value):
        return bytes([tag, len(value)]) + value

    # SNMPv2-MIB::snmpTrapOID.0 = linkDown or linkUp, IF-MIB::ifIndex.1 = 1
    ident = bytes.fromhex("060a2b06010603010104010006092b06010603010105") + bytes([direction])
    index = bytes.fromhex("060a2b060102010202010101020101")
    binds = item(48, item(48, ident) + item(48, index))
    pdu = item(167, bytes.fromhex("020101020100020100") + binds)
    return udp(item(48, b"\x02\x01\x01" + item(4, KEY) + pdu), 162)


def test_correlate_only_the_correct_port_and_collector():
    assert peer.decode(trap(3), KEY, 1) == ("snmp", "down")
    assert peer.decode(trap(4), KEY, 1) == ("snmp", "up")
    assert peer.decode(udp(LINK), KEY, 1) == ("link", "down")
    assert peer.decode(udp(LINE), KEY, 1) == ("lineproto", "up")
    assert peer.decode(udp(LINK.replace(b"Ethernet1", b"Ethernet2")), KEY, 1) is None
    assert peer.decode(udp(LINK, 1514), KEY, 1) is None
    assert peer.decode(udp(b"%SYS-5-CONFIG_I: changed"), KEY, 1) is None
    with pytest.raises(ValueError, match="index"):
        peer.decode(trap(3), KEY, 2)
    with pytest.raises(ValueError, match="community"):
        peer.decode(trap(3), b"unrelated", 1)


def test_only_valid_control_probes_count():
    echo = b"\x08\x00\x00\x00\x00\x01\x00\x02"
    packet = frame(1, echo[:2] + struct.pack("!H", checksum(echo)) + echo[4:])
    assert peer.decode(packet, KEY, 1) == ("echo", None)
    with pytest.raises(ValueError, match="probe"):
        peer.decode(packet[:-1] + b"\x03", KEY, 1)


@pytest.mark.parametrize(
    "packet",
    [
        udp(LINK)[:-1],
        udp(LINK)[:-1] + b"x",
        udp(LINK.replace(b"down", b"unknown")),
        b"\x01" + udp(LINK)[1:],
        udp(LINK)[:24] + b"\x00\x00" + udp(LINK)[26:],
    ],
)
def test_never_count_malformed_messages_as_silence(packet):
    with pytest.raises(ValueError):
        peer.decode(packet, KEY, 1)


def report():
    phases = {}
    for name in ("before", "snmp-off", "logging-off", "both-off", "restored"):
        snmp = name not in ("snmp-off", "both-off")
        log = name not in ("logging-off", "both-off")
        phases[name] = {"snmp_enabled": snmp, "logging_enabled": log}
        for state in ("down", "up"):
            phases[name][state] = {
                "confirmed": state,
                "echo": 1,
                "snmp": int(snmp),
                "link": int(log),
                "lineproto": int(log),
            }
    return {
        "phases": phases,
        "ifindex": 1,
        "first_down_seconds": 120,
        "first_down_traps_ms": [52300],
        "seconds_per_transition": 45,
        "quiet_seconds": 4,
        "unexpected": [],
        "edge_sha256": hashlib.sha256(b"readback").hexdigest(),
    }


@pytest.mark.parametrize(
    "phase,field,value",
    [
        ("before", "link", 0),
        ("before", "lineproto", 0),
        ("snmp-off", "snmp", 1),
        ("snmp-off", "link", 0),
        ("logging-off", "snmp", 0),
        ("logging-off", "lineproto", 1),
        ("both-off", "echo", 0),
        ("both-off", "snmp", 1),
        ("restored", "snmp", 0),
        ("restored", "link", 2),
        ("restored", "confirmed", "down"),
    ],
)
def test_reject_missing_or_swapped_events_and_dead_collector(phase, field, value):
    result = report()
    peer.verify(result, b"readback")
    result["phases"][phase]["up"][field] = value
    with pytest.raises(ValueError):
        peer.verify(result, b"readback")


def test_require_correct_interface_and_configuration():
    result = report()
    with pytest.raises(ValueError):
        peer.verify(result, b"other")
    result["ifindex"] = True
    with pytest.raises(ValueError):
        peer.verify(result, b"readback")


def test_late_messages_are_recorded_but_never_credited(monkeypatch):
    class Receiver:
        def recv(self, size):
            return udp(LINE)

    ready = iter([([1], [], []), ([], [], [])])
    monkeypatch.setattr(peer.select, "select", lambda *_: next(ready))
    unexpected = []
    counts = peer.observe(Receiver(), KEY, 1, None, 4, unexpected, "before snmp-off/down")
    assert not any(counts.values())
    assert unexpected == [{"window": "before snmp-off/down", "channel": "lineproto", "state": "up"}]
    sample = report()
    sample["unexpected"] = unexpected
    with pytest.raises(ValueError):
        peer.verify(sample, b"readback")


def test_device_assigned_interface_index_can_vary():
    sample = report()
    sample["ifindex"] = 101
    peer.verify(sample, b"readback")
    for value in (0, -1, 2147483648, None, "1"):
        sample["ifindex"] = value
        with pytest.raises(ValueError):
            peer.verify(sample, b"readback")


EDGE = Path(__file__).resolve().parents[2] / "fixtures/captures/iosxe/c8000v-edge"
READBACK = (EDGE / "trial-3/filtered.txt").read_bytes()


def recorded_trial(number):
    trial = EDGE / f"trial-{number}"
    meta = json.loads((trial / "provenance.json").read_bytes())
    assert meta["trial"] == number and meta["mode"] == "link-alerts"
    assert meta["platform"] == "iosxe" and meta["release"] == "17.18.5"
    assert datetime.fromisoformat(meta["started_utc"]) < datetime.fromisoformat(
        meta["finished_utc"]
    )
    assert meta["removed"] and meta["resources"]["network"] == "none"
    assert (trial / meta["filtered_reference"]).read_bytes() == READBACK
    assert meta["filtered_sha256"] == hashlib.sha256(READBACK).hexdigest()
    assert len(verify_edge(READBACK).splitlines()) == meta["selected_lines"] == 24
    data = trial / "link-alerts.json"
    if meta["result"] == "incomplete":
        assert not data.exists() and "observations_sha256" not in meta
        return meta, None
    contents = data.read_bytes()
    assert meta["observations_sha256"] == hashlib.sha256(contents).hexdigest()
    sample = json.loads(contents)
    assert sample["edge_sha256"] == meta["filtered_sha256"]
    assert sample["ifindex"] == 1
    for phase in peer.PHASES:
        for state in ("down", "up"):
            control = sample["phases"][phase][state]
            assert control["confirmed"] == state and control["echo"] == 1
    return meta, sample


def test_interrupted_run_has_no_delivery_evidence():
    meta, sample = recorded_trial(4)
    assert meta["runner_exit"] == 1 and sample is None


def test_recorded_late_trap_cannot_prove_suppression():
    meta, sample = recorded_trial(5)
    assert meta["result"] == "timing-mismatch" and meta["runner_exit"] == 1
    assert sample["seconds_per_transition"] == 15
    assert len(sample["unexpected"]) == 7
    assert {"window": "snmp-off/down", "channel": "snmp", "state": "up"} in sample["unexpected"]
    assert sample["phases"]["snmp-off"]["down"]["snmp"] == 1
    assert sample["phases"]["restored"] == report()["phases"]["restored"]
    with pytest.raises(ValueError, match="outside the requested window"):
        peer.verify(sample, READBACK)


def test_longer_second_trial_cannot_credit_the_delayed_baseline_trap():
    meta, sample = recorded_trial(6)
    assert meta["result"] == "timing-mismatch" and meta["runner_exit"] == 1
    assert sample["seconds_per_transition"] == 45
    assert sample["unexpected"] == [{"window": "before/up", "channel": "snmp", "state": "down"}]
    expected = report()["phases"]
    expected["before"]["down"]["snmp"] = 0
    assert sample["phases"] == expected
    with pytest.raises(ValueError, match="outside the requested window"):
        peer.verify(sample, READBACK)


@pytest.mark.parametrize("times", [None, [], [True], [-1], [120000], [1, 2]])
def test_one_initial_trap_is_required_inside_its_own_window(times):
    sample = report()
    sample["first_down_traps_ms"] = times
    with pytest.raises(ValueError, match="initial linkDown"):
        peer.verify(sample, b"readback")


def test_measure_the_first_trap_without_moving_the_deadline(monkeypatch):
    class Receiver:
        def recv(self, size):
            return trap(3)

    ready = iter([([1], [], []), ([], [], [])])
    clock = iter([10, 10, 10, 63.5, 64, 64])
    monkeypatch.setattr(peer.select, "select", lambda *_: next(ready))
    monkeypatch.setattr(peer.time, "monotonic", lambda: next(clock))
    times = []
    counts = peer.observe(Receiver(), KEY, 1, "down", 120, [], "before/down", times)
    assert counts["snmp"] == 1 and times == [53500]


def test_recorded_independent_suppression_and_restoration():
    meta, sample = recorded_trial(7)
    assert meta["result"] == "matched" and meta["runner_exit"] == 0
    assert sample["first_down_traps_ms"] == [57523]
    assert sample["first_down_seconds"] == 120 and sample["seconds_per_transition"] == 45
    assert sample["phases"] == report()["phases"]
    peer.verify(sample, READBACK)


@pytest.mark.parametrize(
    "phase,key,value",
    [
        ("snmp-off", "snmp", 1),
        ("logging-off", "lineproto", 1),
        ("both-off", "echo", 0),
        ("restored", "link", 0),
    ],
)
def test_altered_capture_cannot_pass_replay(phase, key, value):
    _, sample = recorded_trial(7)
    sample["phases"][phase]["down"][key] = value
    with pytest.raises(ValueError, match="unexpected IOS XE link observations"):
        peer.verify(sample, READBACK)
