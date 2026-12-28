from __future__ import annotations

import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

PATH = Path(__file__).resolve().parents[2] / "lab/vyos/rip/rip_peer.py"
SPEC = importlib.util.spec_from_file_location("vyos_rip_worker", PATH)
worker = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(worker)


def test_peer_update_contains_permitted_and_denied_only():
    packet = worker.rip_packet(2, [worker.PERMITTED_ROUTE, worker.DENIED_ROUTE])
    assert worker.parse_rip_packet(packet) == (
        2,
        [("203.0.113.0/24", 1), ("198.18.0.0/24", 1)],
    )
    withdrawn = worker.rip_packet(
        2,
        [(worker.PERMITTED_PREFIX, 16), worker.DENIED_ROUTE],
    )
    assert worker.parse_rip_packet(withdrawn) == (
        2,
        [("203.0.113.0/24", 16), ("198.18.0.0/24", 1)],
    )


@pytest.mark.parametrize("metric", [1, 2])
def test_only_expected_connected_router_export_is_accepted(metric):
    packet = worker.rip_packet(2, [(worker.VYOS_CONNECTED_PREFIX, metric)])
    assert worker.verify_router_export(packet, (worker.VYOS_IP, worker.RIP_PORT))


def test_router_next_hop_may_be_zero_or_the_advertising_router():
    packet = worker.rip_packet(2, [(worker.VYOS_CONNECTED_PREFIX, 1)])
    with_router_nexthop = packet[:16] + bytes((192, 0, 2, 1)) + packet[20:]
    assert worker.verify_router_export(
        with_router_nexthop,
        (worker.VYOS_IP, worker.RIP_PORT),
    )
    bad_nexthop = packet[:16] + bytes((192, 0, 2, 9)) + packet[20:]
    with pytest.raises(worker.WorkerError, match="invalid_rip_packet"):
        worker.parse_rip_packet(bad_nexthop)


def test_other_source_request_and_empty_response_are_ignored():
    packet = worker.rip_packet(2, [(worker.VYOS_CONNECTED_PREFIX, 1)])
    assert not worker.verify_router_export(packet, ("192.0.2.9", worker.RIP_PORT))
    full_request = bytes.fromhex("01020000" + "0000000000000000000000000000000000000010")
    assert not worker.verify_router_export(full_request, (worker.VYOS_IP, worker.RIP_PORT))
    assert not worker.verify_router_export(
        worker.rip_packet(2, []), (worker.VYOS_IP, worker.RIP_PORT)
    )


@pytest.mark.parametrize(
    "routes",
    [
        [("198.19.0.0/24", 1)],
        [("203.0.113.0/24", 2)],
        [("198.51.100.0/24", 1), ("198.19.0.0/24", 1)],
        [("198.51.100.0/24", 1), ("203.0.113.0/24", 2)],
    ],
)
def test_unexpected_router_exports_are_rejected(routes):
    with pytest.raises(worker.WorkerError, match="unexpected_router_export"):
        worker.verify_router_export(
            worker.rip_packet(2, routes),
            (worker.VYOS_IP, worker.RIP_PORT),
        )


@pytest.mark.parametrize(
    "data",
    [
        b"",
        bytes.fromhex("02010000"),
        bytes.fromhex("02020001"),
        bytes.fromhex("01020000"),
        bytes.fromhex("02020000") + bytes(19),
        worker.rip_packet(2, [("198.51.100.0/24", 1)])[:-1],
    ],
)
def test_malformed_rip_packets_fail_closed(data):
    with pytest.raises(worker.WorkerError, match="invalid_rip_packet"):
        worker.parse_rip_packet(data)


def test_full_table_request_is_the_only_accepted_request_form():
    packet = bytes.fromhex("01020000" + "0000000000000000000000000000000000000010")
    assert worker.parse_rip_packet(packet) == (1, [])
    with pytest.raises(worker.WorkerError, match="invalid_rip_packet"):
        worker.parse_rip_packet(bytes.fromhex("01020000") + bytes(20))


def test_network_scope_is_strictly_loopback_free(monkeypatch):
    outputs = iter(
        [
            "rosetta-peer\n",
            "1: lo: <LOOPBACK> mtu 65536 state DOWN\n2: eth1: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 state UP\n",
            "2: eth1 inet 192.0.2.2/30 brd 192.0.2.3 scope global eth1\n",
        ]
    )
    monkeypatch.setattr(worker, "_run_ip", lambda *args: next(outputs))
    worker.verify_namespace_interface()


@pytest.mark.parametrize(
    "addresses",
    [
        "1: lo inet 127.0.0.1/8 scope host lo\n2: eth1 inet 192.0.2.2/30 brd 192.0.2.3 scope global eth1\n",
        "2: eth1 inet 192.0.2.3/30 brd 192.0.2.3 scope global eth1\n",
        "2: eth1 inet 192.0.2.2/30 brd 192.0.2.3 scope global eth1\n2: eth1 inet 192.0.2.6/30 brd 192.0.2.7 scope global eth1\n",
    ],
)
def test_namespace_address_mismatch_is_rejected(monkeypatch, addresses):
    outputs = iter(
        [
            "rosetta-peer\n",
            "1: lo: <LOOPBACK> mtu 65536 state DOWN\n2: eth1: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 state UP\n",
            addresses,
        ]
    )
    monkeypatch.setattr(worker, "_run_ip", lambda *args: next(outputs))
    with pytest.raises(worker.WorkerError, match="address_mismatch"):
        worker.verify_namespace_interface()


def test_worker_emits_events_and_withdraws_only_after_verified_export(monkeypatch, capsys):
    class FakeSocket:
        def __init__(self):
            self.sent = []

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def sendto(self, data, destination):
            self.sent.append((data, destination))

        def recvfrom(self, _size):
            return worker.rip_packet(2, [(worker.VYOS_CONNECTED_PREFIX, 2)]), (
                worker.VYOS_IP,
                worker.RIP_PORT,
            )

    peer_socket = FakeSocket()
    read_fd, write_fd = os.pipe()
    os.write(write_fd, b"WITHDRAW\nEXIT\n")
    os.close(write_fd)
    stdin = SimpleNamespace(fileno=lambda: read_fd)
    monkeypatch.setattr(worker, "verify_namespace_interface", lambda: None)
    monkeypatch.setattr(worker, "open_rip_socket", lambda: peer_socket)
    monkeypatch.setattr(worker.sys, "stdin", stdin)
    ready_calls = 0

    def fake_select(readers, _writers, _errors, _timeout):
        nonlocal ready_calls
        ready_calls += 1
        return ([peer_socket] if ready_calls == 1 else [stdin]), [], []

    monkeypatch.setattr(worker.select, "select", fake_select)
    assert worker.run() == 0
    os.close(read_fd)
    assert capsys.readouterr().out.splitlines() == [
        "STARTED",
        "EXPORT_VERIFIED",
        "WITHDRAWN",
        "DONE",
    ]
    assert len(peer_socket.sent) == 2
    initial, withdrawn = [worker.parse_rip_packet(data)[1] for data, _ in peer_socket.sent]
    assert initial == [(worker.PERMITTED_PREFIX, 1), (worker.PEER_DENIED_PREFIX, 1)]
    assert withdrawn == [(worker.PERMITTED_PREFIX, 16), (worker.PEER_DENIED_PREFIX, 1)]


@pytest.mark.parametrize("after_withdrawal", [False, True])
def test_late_denied_export_fails_even_after_good_first_packet(
    monkeypatch, capsys, after_withdrawal
):
    from contextlib import nullcontext

    prefixes = iter([worker.VYOS_CONNECTED_PREFIX, worker.VYOS_DENIED_PREFIX])

    def receive(size):
        return worker.rip_packet(2, [(next(prefixes), 1)]), (worker.VYOS_IP, worker.RIP_PORT)

    sock = SimpleNamespace(recvfrom=receive, sendto=lambda data, addr: None)
    control = SimpleNamespace(fileno=lambda: 42)
    events = iter([sock, control, sock] if after_withdrawal else [sock, sock])
    monkeypatch.setattr(worker, "verify_namespace_interface", lambda: None)
    monkeypatch.setattr(worker, "open_rip_socket", lambda: nullcontext(sock))
    monkeypatch.setattr(worker.sys, "stdin", control)
    monkeypatch.setattr(worker, "os", SimpleNamespace(read=lambda *_: b"WITHDRAW\n"))
    monkeypatch.setattr(worker.select, "select", lambda *_: ([next(events)], [], []))
    with pytest.raises(worker.WorkerError, match="unexpected_router_export"):
        worker.run()
    expected = ["STARTED", "EXPORT_VERIFIED"]
    if after_withdrawal:
        expected.append("WITHDRAWN")
    assert capsys.readouterr().out.splitlines() == expected
