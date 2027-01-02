"""Exercise the isolated NAT peer without opening any host network sockets."""

import socket
import struct
from unittest.mock import patch

import pytest

from lab.c8000v import edge_peer as peer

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
