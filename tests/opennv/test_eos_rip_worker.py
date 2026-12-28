from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
WORKER_PATH = ROOT / "lab" / "eos" / "rip" / "peer_worker.py"
SPEC = importlib.util.spec_from_file_location("eos_rip_peer_worker", WORKER_PATH)
assert SPEC is not None and SPEC.loader is not None
worker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worker)


def test_worker_uses_only_fixed_lab_peer_endpoints_and_ripv2_multicast():
    assert worker.PEER_IP == "192.0.2.102"
    assert worker.EOS_IP == "192.0.2.101"
    assert worker.PEER_PREFIX == "203.0.113.0/24"
    assert worker.EOS_PREFIX == "198.51.100.1/32"
    assert worker.RIP_GROUP == "224.0.0.9"
    assert worker.RIP_PORT == 520
    assert worker.HARD_TIMEOUT == 60.0


def test_complete_ripv2_response_packet_announcement_and_withdrawal():
    announcement = worker.rip_packet(2, [(worker.PEER_PREFIX, 1)])
    command, rows = worker.parse_rip_packet(announcement)
    assert command == 2
    assert rows == [(worker.PEER_PREFIX, 1)]

    withdrawal = worker.rip_packet(2, [(worker.PEER_PREFIX, 16)])
    assert worker.parse_rip_packet(withdrawal) == (2, [(worker.PEER_PREFIX, 16)])
    assert worker.observe_datagram(
        worker.rip_packet(2, [(worker.EOS_PREFIX, 1)]), (worker.EOS_IP, worker.RIP_PORT)
    )


def test_export_verification_requires_pinned_source_and_exact_prefix_with_live_metric():
    packet = worker.rip_packet(2, [(worker.EOS_PREFIX, 1)])
    assert not worker.observe_datagram(packet, ("192.0.2.103", worker.RIP_PORT))
    assert not worker.observe_datagram(packet, (worker.EOS_IP, 521))
    assert not worker.observe_datagram(
        worker.rip_packet(2, [("198.51.100.0/24", 1)]), (worker.EOS_IP, worker.RIP_PORT)
    )
    assert not worker.observe_datagram(
        worker.rip_packet(2, [(worker.EOS_PREFIX, 16)]), (worker.EOS_IP, worker.RIP_PORT)
    )


def test_standard_full_table_request_is_accepted_without_exporting_extra_routes():
    # RFC 2453's all-routes request uses AFI 0 and metric 16.
    request = bytes.fromhex("010200000000000000000000000000000000000000000010")
    assert worker.parse_rip_packet(request) == (1, [])


@pytest.mark.parametrize(
    "packet",
    [
        b"",
        bytes.fromhex("01010000"),  # RIPv1 is outside this worker's scope.
        bytes.fromhex("03020000"),
        bytes.fromhex("0202000000020000000000000000000000000000"),
        worker.rip_packet(2, [(worker.PEER_PREFIX, 1)])[:-1],
    ],
)
def test_malformed_or_unsupported_rip_packets_fail_closed(packet):
    with pytest.raises(worker.WorkerError, match="^invalid_rip_packet$"):
        worker.parse_rip_packet(packet)


def test_namespace_interface_check_accepts_only_the_pinned_private_topology(monkeypatch):
    responses = iter(
        [
            "rosetta-peer\n",
            "1: lo: <LOOPBACK,UP,LOWER_UP> mtu 65536\n"
            "4: labdata0: <BROADCAST,UP,LOWER_UP> mtu 1500\n",
            "1: lo    inet 127.0.0.1/8 scope host lo\n"
            "4: labdata0    inet 192.0.2.102/30 brd 192.0.2.103 scope global labdata0\n",
        ]
    )
    monkeypatch.setattr(worker, "_run_ip", lambda *_args: next(responses))
    worker.verify_namespace_interface()


def test_namespace_interface_check_rejects_other_addresses_or_interfaces(monkeypatch):
    responses = iter(
        [
            "rosetta-peer\n",
            "1: lo: <LOOPBACK,UP,LOWER_UP>\n"
            "4: labdata0: <BROADCAST,UP,LOWER_UP>\n"
            "5: eth0: <BROADCAST,UP,LOWER_UP>\n",
        ]
    )
    monkeypatch.setattr(worker, "_run_ip", lambda *_args: next(responses))
    with pytest.raises(worker.WorkerError, match="^interface_state_mismatch$"):
        worker.verify_namespace_interface()
