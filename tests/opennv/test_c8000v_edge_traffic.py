"""Exercise the isolated NAT peer without opening any host network sockets."""

import json
import socket
import struct
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import pytest

from lab.c8000v import edge_peer as peer
from lab.c8000v import replay_edge
from opennv_rosetta import ROOT, parse

PORTS = [45000, 1025]
FLOWS = {step.name: step for step in peer.exchanges(PORTS)}


def endpoints(frame):
    src, dst = (socket.inet_ntoa(frame[i : i + 4]) for i in (26, 30))
    sport, dport = struct.unpack("!HH", frame[34:38])
    return (src, sport, dst, dport)


def test_overload_uses_the_same_inside_port_and_inverts_both_allocations():
    for i, label in enumerate(("a", "b")):
        inside = (f"192.0.2.{21 + i}", 45000)
        outside = ("198.51.100.1", PORTS[i])
        remote = ("198.51.100.10", 9500)
        request = FLOWS[f"client-{label}"]
        reply = FLOWS[f"reply-{label}"]
        assert endpoints(request.frame()) == inside + remote
        assert endpoints(request.frame(True)) == outside + remote
        assert endpoints(reply.frame()) == remote + outside
        assert endpoints(reply.frame(True)) == remote + inside
    assert FLOWS["reply-b"].frame(True)[:6] != FLOWS["reply-a"].frame(True)[:6]


@pytest.mark.parametrize(
    "incoming,returning,host,remote_port,proto",
    [
        ("udp-in", "udp-out", "192.0.2.11", 46011, 17),
        ("tcp-syn", "tcp-syn-ack", "192.0.2.10", 46010, 6),
        ("tcp-data", "tcp-response", "192.0.2.10", 46010, 6),
    ],
)
def test_static_service_and_reply_use_opposite_sides(incoming, returning, host, remote_port, proto):
    request, reply = FLOWS[incoming], FLOWS[returning]
    public = ("198.51.100.1", 8443)
    inside = (host, 443)
    remote = ("198.51.100.10", remote_port)
    assert endpoints(request.frame()) == remote + public
    assert endpoints(request.frame(True)) == remote + inside
    assert endpoints(reply.frame()) == inside + remote
    assert endpoints(reply.frame(True)) == public + remote
    assert request.frame()[23] == reply.frame()[23] == proto
    assert request.frame()[22] == 64 and request.frame(True)[22] == 63


def test_tcp_and_control_frames():
    assert [flow.frame()[47] for flow in FLOWS.values() if flow.flags] == [2, 18, 16, 24, 24, 16]
    assert FLOWS["tcp-response"].ack == FLOWS["tcp-data"].seq + len(FLOWS["tcp-data"].payload)
    assert FLOWS["tcp-final-ack"].ack == FLOWS["tcp-response"].seq + len(
        FLOWS["tcp-response"].payload
    )
    assert endpoints(FLOWS["udp-control"].frame())[3] == 8444
    assert endpoints(FLOWS["udp-after-control"].frame())[3] == 8443


@pytest.mark.parametrize("offset", [22, 24, 34, 40, 46])
def test_corrupt_routed_frame_fails_verification(offset):
    frame = bytearray(FLOWS["udp-in"].frame(True))
    frame[offset] ^= 1
    with pytest.raises(ValueError):
        peer.digest(peer.INSIDE, bytes(frame))


def test_port_and_ethernet_addresses_are_bound_to_receipt():
    frame = FLOWS["tcp-data"].frame(True)
    actual = peer.digest(peer.INSIDE, frame)
    assert peer.digest(peer.OUTSIDE, frame) != actual
    assert peer.digest(peer.INSIDE, bytes(6) + frame[6:]) != actual


@pytest.mark.parametrize("scenario", ["ok", "missing", "swapped", "control-delivery", "late"])
def test_exercise_requires_matched_ordered_replies_and_a_quiet_control(scenario):
    report = {
        "schema": peer.SCHEMA,
        "readback_sha256": "d" * 64,
        "ports": [0, 0],
        "steps": [],
        "observed": [],
        "unexpected": 0,
    }
    pending = []

    def send(links, flow):
        expected = FLOWS[flow.name]
        assert flow.frame() == expected.frame()
        if scenario == "missing" and flow.name == "reply-b":
            return
        if flow.name == "udp-control" and scenario != "control-delivery":
            return
        if scenario == "swapped" and flow.name == "reply-b":
            expected = FLOWS["reply-a"]
        pending.append((1 - expected.ingress, expected.frame(True)))
        if scenario == "late" and flow.name == "udp-after-control":
            pending.append(pending[-1])

    def receive(links, seconds):
        while pending:
            yield pending.pop(0)

    with (
        patch.object(peer, "warm"),
        patch.object(peer, "send", send),
        patch.object(peer, "receive", receive),
    ):
        if scenario == "ok":
            peer.exercise([], report)
            assert report["ports"] == PORTS
            assert len(report["observed"]) == 13
            peer.verify(report)
        else:
            with pytest.raises(ValueError):
                peer.exercise([], report)
            with pytest.raises(ValueError):
                peer.verify(report)


def test_iosxe_trial_three_observed_flows_match_the_saved_router_configuration():
    root = Path(__file__).parents[2]
    trial = root / "fixtures/captures/iosxe/c8000v-edge/trial-3"
    record = json.loads((trial / "provenance.json").read_text())
    assert record["mode"] == "edge-traffic" and record["release"] == "17.18.5"
    assert record["runner_exit"] == 0 and record["removed"] and record["verified_readback"]
    assert record["runner_revision"] == "25bb3cf93d50a977911012bc41076bde8b117868"
    assert record["resources"]["network"] == "none" and not record["resources"]["host_mounts"]
    assert (
        sha256((root / record["candidate"]).read_bytes()).hexdigest()
        == (record["runner_sha256"]["lab/c8000v/edge.cfg"])
    )
    raw = (trial / "filtered.txt").read_bytes()
    assert raw == (trial.parent / "trial-2/filtered.txt").read_bytes()
    assert sha256(raw).hexdigest() == record["filtered_sha256"]
    body = replay_edge.verify(raw)
    assert sha256(body.encode()).hexdigest() == record["readback_sha256"]
    nat = parse("iosxe", body)[ROOT]["nat44"]
    (overload,) = nat["dynamic-mapping"]
    assert (overload["interface"], overload["access-list"], overload["overload"]) == (
        "GigabitEthernet2",
        "LAN",
        True,
    )
    assert {
        (
            r["protocol"],
            r["global-interface"],
            r["global-port"],
            r["local-address"],
            r["local-port"],
        )
        for r in nat["static-mapping"]
    } == {
        ("tcp", "GigabitEthernet2", 8443, "192.0.2.10", 443),
        ("udp", "GigabitEthernet2", 8443, "192.0.2.11", 443),
    }
    capture = (trial / "edge-traffic.json").read_bytes()
    assert (
        sha256(capture).hexdigest()
        == record["traffic_sha256"]
        == ("f6cd6b2a84e2b20ace52a7fd5f74414e29ab39c90fba823ad11b3d21e7022193")
    )
    result = json.loads(capture)
    peer.verify(result, sha256(raw).hexdigest())
    assert peer.encode(result) == capture
    assert len(result["observed"]) == record["matched_datagrams"] == 13
    assert result["ports"] == [5062, 5063]
    assert record["unmapped_udp_port"] == 8444 and record["observation_seconds"] == 3


def test_joint_replay_cli_rejects_unbound_or_incomplete_reports(tmp_path, monkeypatch, capsys):
    import sys

    trial = Path(__file__).parents[2] / "fixtures/captures/iosxe/c8000v-edge/trial-3"
    path = tmp_path / "traffic.json"
    source = (trial / "edge-traffic.json").read_bytes()
    monkeypatch.setattr(
        sys, "argv", ["replay_edge", str(trial / "filtered.txt"), "--traffic", str(path)]
    )
    path.write_bytes(source)
    replay_edge.main()
    assert "24 settings and 13 routed datagrams matched" in capsys.readouterr().out
    report = json.loads(source)
    report["readback_sha256"] = "0" * 64
    for invalid in [peer.encode(report), source[:-5], b" " * 4097, source + b"\n"]:
        path.write_bytes(invalid)
        with pytest.raises(SystemExit) as exc:
            replay_edge.main()
        assert exc.value.code == 1
        assert not capsys.readouterr().out
