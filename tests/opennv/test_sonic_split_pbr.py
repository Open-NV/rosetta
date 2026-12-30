"""Offline boundary checks for the isolated packaged-FRR PBR worker."""

import socket
import struct
from pathlib import Path

from lab.sonic.split.pbr import guest

ROOT = Path(__file__).parents[2]
WORKER = ROOT / "lab/sonic/split/pbr/guest.py"
README = ROOT / "lab/sonic/split/pbr/README.md"


def test_worker_has_real_source_policy_and_two_nexthops():
    source = WORKER.read_text()
    assert "match src-ip 198.51.100.10/32" in source
    assert "nexthop 203.0.113.6 Ethernet8" in source
    assert '"Ethernet4"' in source and '"Ethernet8"' in source
    assert '"baseline": baseline' in source
    assert '"pbr_selected": selected' in source
    assert '"policy_removed": restored' in source
    assert 'source_pair("baseline", "Ethernet4")' in source
    assert 'source_pair("policy", "Ethernet8")' in source
    assert 'source_pair("withdrawn", "Ethernet4")' in source
    assert guest.STEPS == (
        "preflight",
        "namespaces",
        "interfaces",
        "daemons",
        "baseline-matched-source",
        "baseline-control-source",
        "policy-install",
        "policy-readback",
        "withdrawal-readback",
        "policy-matched-source",
        "policy-control-source",
        "policy-withdraw",
        "withdrawn-matched-source",
        "withdrawn-control-source",
    )


def test_worker_uses_private_namespaces_and_live_echoes():
    source = WORKER.read_text()
    assert '["unshare", "--net", "sleep", "150"]' in source
    assert '"nsenter"' in source
    assert '"ping"' in source
    assert "socket.AF_PACKET" in source
    assert "PACKET_OUTGOING = 4" in source
    assert '"pbrd"' in source
    assert '"Ethernet0"' in source


def _echo_frame(source, destination, sequence):
    payload = b"rosetta-pbr"
    icmp = bytearray(struct.pack("!BBHHH", 8, 0, 0, 0x4321, sequence) + payload)
    struct.pack_into("!H", icmp, 2, guest.Lab.checksum(bytes(icmp)))
    ip = bytearray(
        struct.pack(
            "!BBHHHBBH4s4s",
            0x45,
            0,
            20 + len(icmp),
            sequence,
            0,
            64,
            socket.IPPROTO_ICMP,
            0,
            socket.inet_aton(source),
            socket.inet_aton(destination),
        )
    )
    struct.pack_into("!H", ip, 10, guest.Lab.checksum(bytes(ip)))
    return b"\x02\x00\x00\x00\x00\x01\x02\x00\x00\x00\x00\x02\x08\x00" + ip + icmp


def test_packet_probe_parser_requires_outgoing_valid_icmp_bytes():
    frame = _echo_frame(guest.MATCH, guest.TARGET, 3)
    assert guest.Lab.probe_sequence(frame, guest.PACKET_OUTGOING, guest.MATCH) == 3
    assert guest.Lab.probe_sequence(frame, 0, guest.MATCH) is None
    assert guest.Lab.probe_sequence(frame[:-1], guest.PACKET_OUTGOING, guest.MATCH) is None
    assert guest.Lab.probe_sequence(frame, guest.PACKET_OUTGOING, guest.CONTROL) is None
    damaged = frame[:-1] + bytes([frame[-1] ^ 1])
    assert guest.Lab.probe_sequence(damaged, guest.PACKET_OUTGOING, guest.MATCH) is None


def test_worker_does_not_start_or_modify_container_or_host_services():
    source = WORKER.read_text()
    assert 'subprocess.run(["docker"' not in source
    assert "systemctl" not in source.lower()
    assert 'Path("/etc/frr/daemons")' in source
    assert '["pbrd=no"]' in source
    assert '"startup_setting_changed": False' in source
    assert '"phase": "failed", "step": lab.step' in source
    assert '"-q", "-w"' not in source
    assert '"198.51.100.0/24", "via", "203.0.113.10", "dev", "Ethernet0"' in source


def test_readme_limits_the_claim_to_packaged_frr_and_linux_dataplane():
    text = README.read_text()
    assert "does not exercise SONiC CONFIG_DB" in text
    assert "ASIC\nprogramming" in text
    assert "pbrd=no" in text
    assert "exactly three distinct" in text
