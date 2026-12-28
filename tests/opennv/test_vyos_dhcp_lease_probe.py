from __future__ import annotations

import hashlib
import ipaddress
import struct
from importlib import import_module
from pathlib import Path

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.model import ROOT

ROOT_DIR = Path(__file__).resolve().parents[2]
PROBE_DIR = ROOT_DIR / "lab/vyos/dhcp-lease"
probe = import_module("lab.vyos.dhcp-lease.probe")
report = import_module("lab.vyos.dhcp-lease.report")


def response(xid: int, message_type: int, address: str = "192.0.2.100") -> bytes:
    options = bytearray((53, 1, message_type))
    for code, value in (
        (54, "192.0.2.1"),
        (1, "255.255.255.0"),
        (3, "192.0.2.1"),
        (6, "192.0.2.53"),
    ):
        options.extend((code, 4))
        options.extend(ipaddress.IPv4Address(value).packed)
    options.extend((51, 4))
    options.extend(struct.pack("!I", probe.LEASE_SECONDS))
    options.append(255)
    packet = bytearray(236)
    packet[0:4] = bytes((2, 1, 6, 0))
    struct.pack_into("!I", packet, 4, xid)
    packet[16:20] = ipaddress.IPv4Address(address).packed
    packet[28:34] = bytes.fromhex(probe.CLIENT_MAC.replace(":", ""))
    return bytes(packet) + b"\x63\x82\x53\x63" + bytes(options)


def readback_mask() -> str:
    return probe.encode_readback(probe.CANDIDATE, [])


def success_line() -> str:
    return "ROSETTA_DHCP status=PASS offer=1 ack=1 address_in_pool=1 subnet_mask=1 router_option=1 dns_option=1 lease_option=3600 client_address=1 client_default_route=1 cleanup=1"


def test_candidate_is_typed_and_has_no_network_server_dependency():
    from opennv_rosetta.dhcp_scopes import Projection as DHCPProjection
    from opennv_rosetta.native import inspect
    from opennv_rosetta.rpki import Projection as RPKIProjection
    from opennv_rosetta.vyos_paths import require_valid

    native = (PROBE_DIR / "candidate.set").read_text(encoding="ascii")
    assert native == probe.CANDIDATE
    require_valid(native)
    candidate = parse("vyos", native)
    assert parse("vyos", translate("vyos", candidate)) == candidate
    assert candidate[ROOT]["interfaces"]["interface"][0]["name"] == "br192"
    statements = inspect("vyos", probe.CANDIDATE).statements
    dhcp, rpki = DHCPProjection("vyos"), RPKIProjection("vyos")
    for statement in statements:
        if statement.fields[1] == "service":
            assert dhcp.consume(statement)
        elif statement.fields[1] == "protocols":
            assert rpki.consume(statement)
        else:
            assert statement.fields[1:3] == ("interfaces", "bridge")
    dhcp_data, rpki_data = dhcp.data(), rpki.data()
    assert dhcp_data
    assert rpki_data
    assert len(rpki_data["cache"]) == 2
    assert "198.51.100.20" in probe.CANDIDATE
    assert "203.0.113.20" in probe.CANDIDATE
    assert "lab.invalid" in probe.CANDIDATE
    assert hashlib.sha256(native.encode()).hexdigest() == report.CANDIDATE_SHA256


def test_packet_builder_and_realistic_offer_ack_parse():
    xid = 0x12345678
    discover = probe.build_packet(xid, 1)
    requested = probe.build_packet(xid, 3, requested="192.0.2.100", server="192.0.2.1")
    assert probe.parse_options(discover)[53] == b"\x01"
    assert probe.parse_options(requested)[50] == b"\xc0\x00\x02\x64"
    assert probe.parse_options(requested)[54] == b"\xc0\x00\x02\x01"
    yiaddr, options = probe.parse_response(response(xid, 2), xid)
    assert probe._check_fields(yiaddr, options, 2) == {
        "address": "192.0.2.100",
        "router": "192.0.2.1",
        "dns": "192.0.2.53",
        "lease": 3600,
    }
    yiaddr, options = probe.parse_response(response(xid, 5), xid)
    assert probe._check_fields(yiaddr, options, 5)["lease"] == 3600


def test_response_parser_rejects_truncated_and_wrong_xid():
    with pytest.raises(ValueError):
        probe.parse_response(b"short", 1)
    with pytest.raises(ValueError):
        probe.parse_response(response(2, 2), 1)


def test_out_of_pool_offer_is_rejected():
    yiaddr, options = probe.parse_response(response(1, 2, "192.0.2.200"), 1)
    with pytest.raises(probe.Failed):
        probe._check_fields(yiaddr, options, 2)


def test_report_decodes_only_full_readback_and_allowlisted_success():
    sha = "a" * 64
    progress = "\n".join(
        (
            "start " + sha,
            "login",
            "shell",
            "verified",
            "started",
            "readback " + readback_mask(),
            success_line(),
        )
    )
    decoded = report.decode_progress(progress, sha, 0)
    assert decoded["status"] == "pass"
    assert decoded["metrics"]["lease_option"] == probe.LEASE_SECONDS
    assert decoded["readback"].splitlines() == [
        line for line in probe.CANDIDATE.splitlines() if line
    ]


@pytest.mark.parametrize(
    "line",
    [
        success_line().replace("dns_option=1", "dns_option=0"),
        success_line().replace("lease_option=3600", "lease_option=3601"),
        success_line() + " address=192.0.2.100",
        success_line().replace("client_address=1", "client_address=2"),
    ],
)
def test_report_rejects_missing_or_extra_success_claims(line):
    progress = "\n".join(
        (
            "start " + "b" * 64,
            "login",
            "shell",
            "verified",
            "started",
            "readback " + readback_mask(),
            line,
        )
    )
    with pytest.raises(ValueError):
        report.decode_progress(progress, "b" * 64, 0)


def test_report_rejects_unknown_failure_or_incomplete_readback():
    progress = "\n".join(("start " + "c" * 64, "login", "shell", "fail network"))
    with pytest.raises(ValueError):
        report.decode_progress(progress, "c" * 64, 1)
    with pytest.raises(ValueError):
        report.decode_progress(
            "\n".join(("start " + "c" * 64, "login", "shell", "verified", "started")), "c" * 64, 0
        )


def test_child_failure_enum_does_not_leak_values():
    assert (
        probe.marker("FAIL", "discover_timeout")
        == "ROSETTA_DHCP status=FAIL reason=discover_timeout"
    )
    assert probe.marker("FAIL", "192.0.2.100") == "ROSETTA_DHCP status=FAIL reason=internal"


def test_broadcast_failure_is_redacted_and_separate_from_no_dhcp_reply():
    class Unavailable:
        def sendto(self, packet, destination):
            assert destination == ("255.255.255.255", 67)
            raise OSError("private operating system detail")

    with pytest.raises(probe.Failed, match="^broadcast_send$"):
        probe._broadcast(Unavailable(), b"synthetic")
