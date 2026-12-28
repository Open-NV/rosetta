"""Offline tests for allowlisted split-prefix EOS RIP peer modes."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).parents[2]
WORKER_PATH = ROOT / "lab" / "eos" / "rip" / "peer_worker.py"
SPEC = importlib.util.spec_from_file_location("eos_rip_filtered_peer_worker", WORKER_PATH)
assert SPEC is not None and SPEC.loader is not None
worker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worker)


@pytest.mark.parametrize(
    "mode,expected",
    [("a", "198.51.100.1/32"), ("b", "198.51.100.2/32")],
)
def test_filtered_modes_pin_one_c_eos_host_route(mode, expected):
    assert worker.FILTERED_EOS_PREFIXES[mode] == expected
    packet = worker.rip_packet(2, [(expected, 1)])
    assert worker.observe_filtered_datagram(packet, (worker.EOS_IP, worker.RIP_PORT), mode)
    assert not worker.observe_filtered_datagram(
        worker.rip_packet(2, [(expected, 16)]), (worker.EOS_IP, worker.RIP_PORT), mode
    )


@pytest.mark.parametrize("mode", ["a", "b"])
def test_filtered_peer_announcement_and_withdrawal_have_both_exact_prefixes(mode):
    sent = []

    class Socket:
        def sendto(self, packet, destination):
            sent.append((worker.parse_rip_packet(packet), destination))

    sock = Socket()
    worker.send_prefix(sock, 1, mode)
    worker.send_prefix(sock, 16, mode)
    assert sent == [
        (
            (2, [(prefix, 1) for prefix in worker.FILTERED_PREFIXES]),
            (worker.RIP_GROUP, worker.RIP_PORT),
        ),
        (
            (2, [(prefix, 16) for prefix in worker.FILTERED_PREFIXES]),
            (worker.RIP_GROUP, worker.RIP_PORT),
        ),
    ]


@pytest.mark.parametrize("mode", ["a", "b"])
def test_filtered_mode_rejects_any_other_live_ceos_prefix_even_after_withdrawal(mode):
    expected = worker.FILTERED_EOS_PREFIXES[mode]
    opposite = worker.FILTERED_EOS_PREFIXES["b" if mode == "a" else "a"]
    other = "198.51.100.3/32"
    for prefix in (opposite, other):
        packet = worker.rip_packet(2, [(prefix, 1)])
        with pytest.raises(worker.WorkerError, match="^unexpected_eos_export$"):
            worker.observe_filtered_datagram(
                packet, (worker.EOS_IP, worker.RIP_PORT), mode, withdrawn=True
            )
    # The selected local host route remains live after the peer withdraws its own routes.
    assert worker.observe_filtered_datagram(
        worker.rip_packet(2, [(expected, 1)]),
        (worker.EOS_IP, worker.RIP_PORT),
        mode,
        withdrawn=True,
    )


def test_filtered_observer_ignores_other_sources_and_rip_requests():
    packet = worker.rip_packet(2, [("198.51.100.3/32", 1)])
    assert not worker.observe_filtered_datagram(packet, ("192.0.2.99", worker.RIP_PORT), "a")
    request = bytes.fromhex("010200000000000000000000000000000000000000000010")
    assert not worker.observe_filtered_datagram(request, (worker.EOS_IP, worker.RIP_PORT), "a")


@pytest.mark.parametrize("mode", ["", "c", "A", "aa", 1])
def test_worker_rejects_non_allowlisted_mode_before_namespace_inspection(mode, monkeypatch):
    monkeypatch.setattr(
        worker, "verify_namespace_interface", lambda: pytest.fail("namespace touched")
    )
    with pytest.raises(worker.WorkerError, match="^invalid_worker_mode$"):
        worker.run(mode)


@pytest.mark.parametrize("mode", ["a", "b"])
def test_host_supplied_command_line_mode_is_passed_as_one_literal(monkeypatch, mode):
    received = []
    monkeypatch.setattr(worker.sys, "argv", ["-c", mode])
    monkeypatch.setattr(worker, "run", lambda selected=None: received.append(selected) or 0)
    assert worker.main() == 0
    assert received == [mode]


def test_mode_a_requires_three_separate_observations_until_five_seconds(monkeypatch):
    clock = [0.0]
    events = []
    first = worker.rip_packet(2, [(worker.FILTERED_EOS_PREFIXES["a"], 1)])
    incoming = [
        (first, (worker.EOS_IP, worker.RIP_PORT)),
        (first, (worker.EOS_IP, worker.RIP_PORT)),
        (first, (worker.EOS_IP, worker.RIP_PORT)),
        (first, (worker.EOS_IP, worker.RIP_PORT)),
    ]

    class FakeSocket:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def sendto(self, packet, destination):
            sent.append((worker.parse_rip_packet(packet), destination))

        def recvfrom(self, _size):
            return incoming.pop(0)

    sent = []
    sock = FakeSocket()
    stdin = SimpleNamespace(fileno=lambda: 0)
    controls = iter([b"WITHDRAW\n", b"EXIT\n"])
    schedule = iter(
        [
            (0.0, "sock"),
            (4.9, "sock"),
            (5.2, "sock"),
            (5.3, "stdin"),
            (5.4, "sock"),
            (5.5, "stdin"),
        ]
    )

    def fake_select(_read, _write, _error, _timeout):
        clock[0], ready = next(schedule)
        return ([sock] if ready == "sock" else [stdin], [], [])

    monkeypatch.setattr(worker, "verify_namespace_interface", lambda: None)
    monkeypatch.setattr(worker, "open_rip_socket", lambda: sock)
    monkeypatch.setattr(worker.select, "select", fake_select)
    monkeypatch.setattr(worker.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(worker.os, "read", lambda *_args: next(controls))
    monkeypatch.setattr(worker.sys, "stdin", stdin)
    monkeypatch.setattr(worker, "event", events.append)

    assert worker.run("a") == 0
    assert events == [
        "peer_listener_ready",
        "peer_prefix_sent",
        "export_verified",
        "withdrawal_sent",
        "completed",
    ]
    assert [packet for packet, _destination in sent] == [
        (2, [(prefix, 1) for prefix in worker.FILTERED_PREFIXES]),
        (2, [(prefix, 16) for prefix in worker.FILTERED_PREFIXES]),
    ]


def test_unapproved_ceos_live_route_after_withdrawal_fails_worker(monkeypatch):
    clock = [0.0]
    events = []
    allowed = worker.rip_packet(2, [(worker.FILTERED_EOS_PREFIXES["b"], 1)])
    forbidden = worker.rip_packet(2, [("198.51.100.3/32", 1)])
    incoming = [
        (allowed, (worker.EOS_IP, worker.RIP_PORT)),
        (allowed, (worker.EOS_IP, worker.RIP_PORT)),
        (forbidden, (worker.EOS_IP, worker.RIP_PORT)),
    ]

    class FakeSocket:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def sendto(self, *_args):
            return None

        def recvfrom(self, _size):
            return incoming.pop(0)

    sock = FakeSocket()
    stdin = SimpleNamespace(fileno=lambda: 0)
    schedule = iter([(0.0, "sock"), (5.1, "sock"), (5.2, "stdin"), (5.3, "sock")])

    def fake_select(_read, _write, _error, _timeout):
        clock[0], ready = next(schedule)
        return ([sock] if ready == "sock" else [stdin], [], [])

    monkeypatch.setattr(worker, "verify_namespace_interface", lambda: None)
    monkeypatch.setattr(worker, "open_rip_socket", lambda: sock)
    monkeypatch.setattr(worker.select, "select", fake_select)
    monkeypatch.setattr(worker.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(worker.os, "read", lambda *_args: b"WITHDRAW\n")
    monkeypatch.setattr(worker.sys, "stdin", stdin)
    monkeypatch.setattr(worker, "event", events.append)

    with pytest.raises(worker.WorkerError, match="^unexpected_eos_export$"):
        worker.run("b")
    assert "withdrawal_sent" in events
    assert "export_verified" in events
