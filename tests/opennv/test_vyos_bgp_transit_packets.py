from __future__ import annotations

import importlib
import json
import socket
import struct

import pytest

probe = importlib.import_module("lab.vyos.bgp_transit.traffic")


class FakeSocket:
    def __init__(self, family, incoming):
        self.family = family
        self.incoming = list(incoming)
        self.bound = None
        self.options = []
        self.closed = False

    def setsockopt(self, *args):
        self.options.append(args)

    def bind(self, address):
        self.bound = address

    def recvmsg(self, _size, _control_size):
        return self.incoming.pop(0)

    def close(self):
        self.closed = True


def packet(family, label, index, *, stage="advertised", hops=41, peer=None, body=None, flags=0):
    source = probe.SOURCES[family]
    peer = peer or (source, probe.PORT)
    level = socket.IPPROTO_IP if family == socket.AF_INET else socket.IPPROTO_IPV6
    kind = socket.IP_TTL if family == socket.AF_INET else socket.IPV6_HOPLIMIT
    return (
        body if body is not None else probe.marker(stage, family, label, index),
        [(level, kind, struct.pack("i", hops))],
        flags,
        peer,
    )


def fake_receive(monkeypatch, *, bad=None):
    packets = []
    for family, targets in ((socket.AF_INET, probe.TARGETS4), (socket.AF_INET6, probe.TARGETS6)):
        for label in targets:
            indexes = range(-3, 8) if label == "control" else range(8)
            packets.extend((family, label, index) for index in indexes)
    if bad:
        family, label, index, changes = bad
        pos = next(i for i, item in enumerate(packets) if item == (family, label, index))
        message = packet(family, label, index)
        packets[pos] = (family, label, index, changes(message))
    by_family = {socket.AF_INET: [], socket.AF_INET6: []}
    for item in packets:
        if len(item) == 4:
            family, label, index, raw = item
        else:
            family, label, index = item
            raw = packet(family, label, index)
        by_family[family].append((label, raw))
    created = []

    def make(family, _kind):
        sock = FakeSocket(family, [])
        created.append(sock)
        return sock

    def choose(readers, _w, _x, _timeout):
        sock = next((sock for sock in readers if sock.incoming), None)
        if sock is None:
            return [], [], []
        return [sock], [], []

    original = probe.receive

    def receive(stage):
        # Bind order is deterministic: IPv4 then IPv6, with target insertion order.
        result = original(stage)
        return result

    monkeypatch.setattr(probe.socket, "socket", make)
    monkeypatch.setattr(probe.select, "select", choose)

    def bind(sock, address):
        sock.bound = address
        targets = probe.TARGETS4 if sock.family == socket.AF_INET else probe.TARGETS6
        label = next(k for k, v in targets.items() if v == address[0])
        sock.incoming = [
            raw for packet_label, raw in by_family[sock.family] if packet_label == label
        ]

    monkeypatch.setattr(FakeSocket, "bind", bind)
    return created


def test_receive_counts_fixed_numbered_packets_and_closes_sockets(monkeypatch, capsys):
    created = fake_receive(monkeypatch)
    counts = probe.receive("advertised")

    assert counts == {
        "v4_control": 8,
        "v4_allowed": 8,
        "v4_denied": 8,
        "v6_control": 8,
        "v6_allowed": 8,
        "v6_denied": 8,
    }
    assert len(created) == 6
    assert all(sock.closed for sock in created)
    assert capsys.readouterr().out == "READY\n"


@pytest.mark.parametrize(
    "changes",
    [
        lambda raw: packet(socket.AF_INET, "allowed", 0, hops=42),
        lambda raw: packet(socket.AF_INET, "allowed", 0, peer=("192.0.2.8", probe.PORT)),
        lambda raw: packet(socket.AF_INET, "allowed", 0, body=b"invalid"),
        lambda raw: packet(socket.AF_INET, "allowed", 0, flags=socket.MSG_TRUNC),
    ],
)
def test_receive_rejects_bad_source_hops_marker_and_truncation(monkeypatch, changes):
    family = socket.AF_INET
    created = fake_receive(monkeypatch, bad=(family, "allowed", 0, changes))
    with pytest.raises(probe.ProbeError):
        probe.receive("advertised")
    assert all(sock.closed for sock in created)


@pytest.mark.parametrize("exit_status", [0, 1])
def test_measure_runs_workers_and_returns_counts_in_documented_order(monkeypatch, exit_status):
    class ReadyStream:
        def readline(self):
            return b"READY\n"

    class Receiver:
        def __init__(self, command, **kwargs):
            self.command = command
            self.returncode = None
            self.stdout = ReadyStream()

        def poll(self):
            return self.returncode

        def communicate(self, timeout=None):
            self.returncode = exit_status
            return (
                json.dumps(
                    {
                        "v4_control": 8,
                        "v4_allowed": 6,
                        "v4_denied": 0,
                        "v6_control": 8,
                        "v6_allowed": 7,
                        "v6_denied": 1,
                    }
                ).encode(),
                None,
            )

        def kill(self):
            self.returncode = -9

    commands = []
    monkeypatch.setattr(
        probe.subprocess,
        "Popen",
        lambda command, **kw: (commands.append(command), Receiver(command))[1],
    )
    monkeypatch.setattr(probe.select, "select", lambda *_args: ([object()], [], []))
    monkeypatch.setattr(
        probe.subprocess,
        "run",
        lambda command, **kw: (commands.append(command), type("R", (), {"returncode": 0})())[1],
    )
    if exit_status:
        with pytest.raises(probe.ProbeError):
            probe.measure("withdrawn")
    else:
        assert probe.measure("withdrawn") == (8, 6, 0, 8, 7, 1)
    assert commands[0][3:8] == ["rosetta-peer", "python3", "-I", "/run/rosetta.py", "receive"]
    assert commands[1][3:8] == ["rosetta-sender", "python3", "-I", "/run/rosetta.py", "send"]


@pytest.mark.parametrize("stage", ["control", "removed", "", "../../x"])
def test_worker_rejects_unsupported_stage(stage):
    with pytest.raises(probe.ProbeError):
        probe.worker("send", stage)
