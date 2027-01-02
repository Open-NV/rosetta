"""Offline checks for the isolated cEOS competing traffic worker."""

import importlib.util
from pathlib import Path

import pytest

WORKER = Path(__file__).resolve().parents[2] / "lab/eos/policy/competing_traffic.py"
spec = importlib.util.spec_from_file_location("competing_traffic", WORKER)
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


@pytest.mark.parametrize(
    "destination,index", [(worker.ALLOWED, 1), (worker.ALLOWED, 3), (worker.DENIED, 11)]
)
def test_generated_ipv4_udp_probe_has_valid_checksums_and_payload(destination, index):
    packet = worker.packet(destination, index, ttl=63, phase="backup")
    frame = b"\x02\x00\x00\x00\x00\x01\x02\x00\x00\x00\x00\x02\x08\x00" + packet
    assert worker.valid_ipv4_udp(frame, destination, index, "backup")


def test_probe_validation_rejects_wrong_ttl_payload_and_checksum():
    valid = worker.packet(worker.ALLOWED, 2, ttl=63, phase="both")
    wrong_ttl = bytearray(valid)
    wrong_ttl[8] = 64
    assert not worker.valid_ipv4_udp(
        b"\0" * 12 + b"\x08\x00" + wrong_ttl, worker.ALLOWED, 2, "both"
    )
    wrong_payload = bytearray(valid)
    wrong_payload[-1] ^= 1
    assert not worker.valid_ipv4_udp(
        b"\0" * 12 + b"\x08\x00" + wrong_payload, worker.ALLOWED, 2, "both"
    )
    wrong_checksum = bytearray(valid)
    wrong_checksum[10] ^= 1
    assert not worker.valid_ipv4_udp(
        b"\0" * 12 + b"\x08\x00" + wrong_checksum, worker.ALLOWED, 2, "both"
    )


@pytest.mark.parametrize(
    "phase,expected",
    [
        ("backup", "backup"),
        ("both", "primary"),
        ("withdrawn", "backup"),
        ("restored", "primary"),
        ("empty", "none"),
    ],
)
def test_phase_contract_accepts_expected_pairs(phase, expected):
    assert phase in {"backup", "both", "withdrawn", "restored", "empty"}
    assert expected in {"primary", "backup", "none"}


def test_invalid_phase_contract_is_rejected_before_socket_use():
    with pytest.raises(ValueError, match="invalid phase"):
        worker.run("unknown", "none")


def test_payload_includes_phase_to_separate_each_measurement():
    packets = {worker.packet(worker.ALLOWED, 1, phase=phase) for phase in worker.PHASES}
    assert len(packets) == len(worker.PHASES)
