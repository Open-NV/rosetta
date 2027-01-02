"""Check the two ACL decisions independently from the IOS XE packet observer."""

import json
import socket
import struct
from pathlib import Path

import pytest

from lab.c8000v import edge_filter_peer as peer
from lab.c8000v.replay import INPUT, OUTPUT
from lab.c8000v.replay_edge_filter import SOURCE, verify
from opennv_rosetta import ConfigError, check_nat_flows

BASE = Path(__file__).resolve().parents[2]
FLOWS = (BASE / "examples/iosxe-nat-edge-filter-flows.json").read_text()
PHASES = {
    "before": (46011, 46014),
    "input_open": (46011, 46012, 46014),
    "output_open": (46011, 46013, 46014),
    "restored": (46011, 46014),
}


def planned_change(config, phase):
    """Remove exactly the binding that is absent during this stage."""
    flows = json.loads(FLOWS)
    if phase == "input_open":
        config = config.replace(" ip access-group WAN-IN in\n", "")
        for case in flows:
            del case["ingress-acl"]
            if case["source-port"] == 46012:
                case["expected"] = flows[0]["expected"]
                case["egress-acl"] = flows[0]["egress-acl"]
    elif phase == "output_open":
        config = config.replace(" ip access-group SERVER-OUT out\n", "")
        for case in flows:
            case.pop("egress-acl", None)
    return config, flows


def check_predictions(source, observations):
    """Check each input header and where a denial occurred against the planned changes."""
    assert [row["phase"] for row in observations] == list(PHASES)
    for row in observations:
        phase = row["phase"]
        config, cases = planned_change(source, phase)
        reply = check_nat_flows("iosxe", config, json.dumps(cases))
        assert reply["passed_known_checks"]
        ports = [port for port, packet in row["observations"] if packet is not None]
        assert tuple(ports) == PHASES[phase]
        for case, result in zip(cases, reply["results"], strict=True):
            blocked = result["actual"] == "blocked-at-ingress"
            assert blocked == (case["source-port"] == 46012 and phase != "input_open")
            if blocked:
                assert result["mapping"] is None and "egress-acl" not in result
            else:
                assert result["actual"] == "static-port" and result["mapping"] == 1
            allowed = not blocked and result.get("egress-acl", {}).get("action") != "deny"
            assert allowed == (case["source-port"] in ports)


def synthetic_capture():
    lines = SOURCE.read_text().splitlines()
    commands = ["exit" if line == "!" else line.strip() for line in lines[1:]]
    header = [
        INPUT,
        "configure terminal",
        lines[0],
        "no logging console",
        *commands,
        "end",
        "terminal length 0",
        OUTPUT,
    ]
    selected = [line for line in lines if line not in {"!", " no shutdown"}]
    return ("\n".join(header + selected) + "\n").encode("ascii")


def test_offline_mapping_and_filter_changes():
    capture = synthetic_capture()
    reference = peer.expected(capture)
    projected = verify(capture, peer.edge.encode(reference))
    check_predictions(projected, reference["phases"])
    assert "no snmp trap link-status" in projected.split("interface GigabitEthernet2")[0]
    assert "no logging event link-status" in projected.split("interface GigabitEthernet2")[1]
    for phase in ("input_open", "output_open"):
        changed, _ = planned_change(projected, phase)
        assert not check_nat_flows("iosxe", changed, FLOWS)["passed_known_checks"]


def test_every_input_and_output_frame_matches_the_public_and_private_headers():
    markers = set()
    for phase in PHASES:
        for case in json.loads(FLOWS):
            probe = peer.probe(phase, case["source-port"])
            for routed in (False, True):
                raw = probe.frame(routed)
                assert raw[23] == socket.IPPROTO_UDP
                assert socket.inet_ntoa(raw[26:30]) == case["source"]
                assert socket.inet_ntoa(raw[30:34]) == (
                    "192.0.2.11" if routed else case["destination"]
                )
                assert struct.unpack("!HH", raw[34:38]) == (
                    case["source-port"],
                    443 if routed else case["destination-port"],
                )
            assert probe.payload not in markers
            markers.add(probe.payload)
    assert len(markers) == 16


@pytest.mark.parametrize(
    "change", ["phase", "port", "missing", "leak", "binding", "digest", "truncated"]
)
def test_replay_rejects_incomplete_or_inconsistent_results(change):
    capture = synthetic_capture()
    reference = peer.expected(capture)
    phases = reference["phases"]
    if change == "phase":
        phases.reverse()
    elif change == "port":
        phases[0]["observations"][0][0] += 1
    elif change == "missing":
        phases[1]["observations"][1][1] = None
    elif change == "leak":
        phases[0]["observations"][2][1] = phases[2]["observations"][2][1]
    elif change == "binding":
        phases[2]["wan_in"] = False
    elif change == "digest":
        capture += b"\n"
    elif change == "truncated":
        phases.pop()
    with pytest.raises(ValueError):
        peer.replay(peer.edge.encode(reference), capture)


def test_wrong_binding_fails_even_if_packet_hashes_match_that_capture():
    header, body = synthetic_capture().split(OUTPUT.encode())
    capture = header + OUTPUT.encode() + body.replace(b"WAN-IN in", b"WAN-IN out")
    with pytest.raises(ConfigError):
        verify(capture, peer.edge.encode(peer.expected(capture)))


@pytest.mark.parametrize("fault", ["none", "leak", "wrong-server", "late", "no-confirmation"])
def test_live_observer_checks_actual_translated_packets_and_state(monkeypatch, fault):
    capture = synthetic_capture()
    report = peer.initial(capture)
    waiting = []
    phases = iter(PHASES)

    def send(links, probe):
        phase = report["phases"][-1]["phase"]
        if probe.sport in PHASES[phase] or fault == "leak":
            if fault == "wrong-server":
                probe = probe._replace(destination=peer.edge.TCP_HOST)
            waiting.append((peer.edge.INSIDE, probe.frame(True)))
            if fault == "late" and probe.sport == 46014:
                waiting.append(waiting[-1])

    def receive(links, seconds):
        if waiting:
            yield waiting.pop(0)

    monkeypatch.setattr(peer.edge, "warm", lambda links: None)
    monkeypatch.setattr(peer.edge, "send", send)
    monkeypatch.setattr(peer.edge, "receive", receive)
    monkeypatch.setattr(
        "builtins.input", lambda: "unknown" if fault == "no-confirmation" else next(phases)
    )
    if fault == "none":
        peer.exercise([], report, capture)
        assert report == peer.expected(capture)
    else:
        with pytest.raises(ValueError):
            peer.exercise([], report, capture)


def test_live_edge_filter_trial_matches_the_four_stage_plan():
    from hashlib import sha256

    folder = BASE / "fixtures/captures/iosxe/c8000v-edge-filter/trial-1"
    meta = json.loads((folder / "provenance.json").read_text())
    filtered = (folder / "filtered.txt").read_bytes()
    packets = (folder / "edge-filter.json").read_bytes()
    assert meta["mode"] == "edge-filter" and meta["result"] == "matched"
    assert meta["runner_exit"] == 0 and meta["removed"]
    assert meta["selected_lines"] == 18
    assert sha256(SOURCE.read_bytes()).hexdigest() == meta["runner_sha256"][meta["candidate"]]
    assert sha256(filtered).hexdigest() == meta["filtered_sha256"]
    assert sha256(packets).hexdigest() == meta["observations_sha256"]
    projected = verify(filtered, packets)
    assert projected == (folder / "running-readback.cfg").read_text()
    assert check_nat_flows("iosxe", SOURCE.read_text(), FLOWS) == check_nat_flows(
        "iosxe", projected, FLOWS
    )
    check_predictions(projected, peer.replay(packets, filtered)["phases"])
