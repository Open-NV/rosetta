from __future__ import annotations

import importlib
import ipaddress
import struct
from unittest.mock import patch

import pytest

probe = importlib.import_module("lab.vyos.relayprobe.probe")


def set_option(raw: bytes, code: int, value: bytes) -> bytes:
    """Replace a single option while preserving the packet's fixed BOOTP header."""
    options = probe.parse_options(raw)
    options[code] = value
    encoded = bytearray(b"\x63\x82\x53\x63")
    for option_code, option_value in options.items():
        encoded.extend((option_code, len(option_value)))
        encoded.extend(option_value)
    encoded.append(255)
    result = raw[:236] + bytes(encoded)
    return result + bytes(max(0, len(raw) - len(result)))


def test_packet_builder_sets_expected_bootp_fields_and_options():
    discover = probe.packet(1)
    offer = probe.packet(2, yiaddr=ipaddress.IPv4Address(probe.CLIENT_IP).packed)

    assert len(discover) >= 300
    assert discover[:4] == bytes((1, 1, 6, 0))
    assert struct.unpack_from("!I", discover, 4)[0] == probe.XID
    assert discover[10:12] == b"\x80\x00"
    assert discover[28:34] == probe.CLIENT_MAC
    assert probe.parse_options(discover)[53] == b"\x01"
    assert offer[:4] == bytes((2, 1, 6, 0))
    assert offer[16:20] == ipaddress.IPv4Address(probe.CLIENT_IP).packed
    assert offer[20:24] == probe.SERVER_ID
    assert offer[24:28] == probe.RELAY_GIADDR
    assert probe.parse_options(offer) == {
        53: b"\x02",
        54: probe.SERVER_ID,
        1: b"\xff\xff\xff\x00",
        51: struct.pack("!I", 3600),
    }


@pytest.mark.parametrize(
    "raw",
    [
        b"short",
        bytes(240),
        probe.packet(1)[:239],
        probe.packet(1)[:243] + b"\x35" + probe.packet(1)[244:],
        probe.packet(1)[:240] + b"\x35\x04\x01\xff",
        probe.packet(1)[:240] + b"\x35\x01\x01\x35\x01\x02\xff",
        probe.packet(1)[:240] + b"\x35\x01\x01",
    ],
)
def test_parse_options_rejects_invalid_cookie_or_option_stream(raw):
    with pytest.raises(ValueError):
        probe.parse_options(raw)


def test_validate_client_response_accepts_offer_and_ack():
    address = ipaddress.IPv4Address(probe.CLIENT_IP).packed
    assert probe._validate_client_response(probe.packet(2, yiaddr=address), 2) is None
    assert probe._validate_client_response(probe.packet(5, yiaddr=address), 5) is None


@pytest.mark.parametrize(
    ("wanted", "mutate"),
    [
        (2, lambda p: p.__setitem__(slice(4, 8), b"\0\0\0\0")),
        (2, lambda p: p.__setitem__(slice(28, 34), b"\x02\0\0\0\0\0")),
        (2, lambda p: p.__setitem__(slice(16, 20), b"\xc0\0\x02\x65")),
        (2, lambda p: p.__setitem__(0, 1)),
        (2, lambda p: p.__setitem__(slice(24, 28), b"\0" * 4)),
        (5, lambda p: p.__setitem__(slice(24, 28), b"\0" * 4)),
        (5, lambda p: p.__setitem__(slice(28, 34), b"\x02\0\0\0\0\0")),
    ],
)
def test_validate_client_response_rejects_bad_identity_or_address(wanted, mutate):
    raw = bytearray(probe.packet(wanted, yiaddr=ipaddress.IPv4Address(probe.CLIENT_IP).packed))
    mutate(raw)
    with pytest.raises(probe.Failed, match="offer_invalid" if wanted == 2 else "ack_invalid"):
        probe._validate_client_response(bytes(raw), wanted)


@pytest.mark.parametrize("wanted", [2, 5])
def test_validate_client_response_rejects_wrong_or_missing_options(wanted):
    raw = probe.packet(wanted, yiaddr=ipaddress.IPv4Address(probe.CLIENT_IP).packed)
    for code, value in (
        (53, bytes((wanted + 1,))),
        (54, b"\xc0\0\x02\x03"),
        (51, struct.pack("!I", 3601)),
    ):
        with pytest.raises(probe.Failed):
            probe._validate_client_response(set_option(raw, code, value), wanted)


class MockSocket:
    def __init__(self, incoming):
        self.incoming = list(incoming)
        self.sent = []
        self.options = []
        self.bound = None
        self.timeout = None

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def setsockopt(self, *args):
        self.options.append(args)

    def bind(self, address):
        self.bound = address

    def settimeout(self, timeout):
        self.timeout = timeout

    def recvfrom(self, _size):
        item = self.incoming.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item

    def sendto(self, data, address):
        self.sent.append((data, address))


def exchange(msgtype: int, *, giaddr=probe.RELAY_GIADDR, peer_port=67):
    raw = bytearray(probe.packet(msgtype))
    raw[3] = 1
    raw[24:28] = giaddr
    if msgtype == 3:
        raw = bytearray(set_option(bytes(raw), 50, ipaddress.IPv4Address(probe.CLIENT_IP).packed))
        raw = bytearray(set_option(bytes(raw), 54, probe.SERVER_ID))
    return bytes(raw), ("192.0.2.100", peer_port)


def run_server(incoming):
    sock = MockSocket(incoming)
    with patch.object(probe.socket, "socket", return_value=sock):
        result = probe.server()
    return result, sock


def test_server_accepts_discover_and_request_and_sends_offer_and_ack(capsys):
    result, sock = run_server((exchange(1), exchange(3)))

    assert result == {"server": 1}
    assert capsys.readouterr().out == "READY\n"
    assert sock.bound == (probe.SERVER_IP, 67)
    assert len(sock.sent) == 2
    for (reply, destination), msgtype in zip(sock.sent, (2, 5), strict=True):
        assert destination == (probe.RELAY_IP, 67)
        assert reply[:3] == bytes((2, 1, 6))
        assert struct.unpack_from("!I", reply, 4)[0] == probe.XID
        assert reply[16:20] == ipaddress.IPv4Address(probe.CLIENT_IP).packed
        assert reply[28:34] == probe.CLIENT_MAC
        assert probe.parse_options(reply)[53] == bytes((msgtype,))


@pytest.mark.parametrize(
    ("first", "reason"),
    [
        (exchange(1, giaddr=b"\0" * 4), "giaddr_invalid"),
        (exchange(1, peer_port=68), "offer_invalid"),
    ],
)
def test_server_rejects_invalid_discover_relay_metadata(first, reason, capsys):
    sock = MockSocket((first,))
    with (
        patch.object(probe.socket, "socket", return_value=sock),
        pytest.raises(probe.Failed, match=reason),
    ):
        probe.server()
    assert sock.sent == []
    assert capsys.readouterr().out == "READY\n"


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda p: p.__setitem__(slice(4, 8), b"\0\0\0\0"), "offer_invalid"),
        (lambda p: p.__setitem__(slice(28, 34), b"\x02\0\0\0\0\0"), "offer_invalid"),
        (lambda p: p.__setitem__(slice(24, 28), b"\0" * 4), "giaddr_invalid"),
        (lambda p: p.__setitem__(3, 2), "offer_invalid"),
        (lambda p: p.__setitem__(10, 0), "offer_invalid"),
    ],
)
def test_server_rejects_invalid_discover_xid_chaddr_or_giaddr(mutate, reason):
    raw, peer = exchange(1)
    bad = bytearray(raw)
    mutate(bad)
    sock = MockSocket(((bytes(bad), peer),))
    with (
        patch.object(probe.socket, "socket", return_value=sock),
        pytest.raises(probe.Failed, match=reason),
    ):
        probe.server()
    assert sock.sent == []


@pytest.mark.parametrize("bad_request", ["address", "server", "message_type"])
def test_server_rejects_invalid_request_fields(bad_request):
    raw, peer = exchange(3)
    if bad_request == "address":
        raw = set_option(raw, 50, ipaddress.IPv4Address("192.0.2.101").packed)
    elif bad_request == "server":
        raw = set_option(raw, 54, ipaddress.IPv4Address("198.51.100.3").packed)
    else:
        raw = set_option(raw, 53, b"\x01")
    sock = MockSocket((exchange(1), (raw, peer)))
    reason = "request_timeout" if bad_request in {"address", "server"} else "ack_invalid"
    with (
        patch.object(probe.socket, "socket", return_value=sock),
        pytest.raises(probe.Failed, match=reason),
    ):
        probe.server()
    assert len(sock.sent) == 1
    assert sock.sent[0][1] == (probe.RELAY_IP, 67)


@pytest.mark.parametrize(
    "first, second, failure",
    [(67, 67, None), (68, 67, "offer_invalid"), (67, 68, "ack_invalid")],
)
def test_client_checks_each_source_port_and_selects_the_offered_server(first, second, failure):
    address = ipaddress.IPv4Address(probe.CLIENT_IP).packed
    sock = MockSocket(
        [
            (probe.packet(code, yiaddr=address), (probe.RELAY_IP, port))
            for code, port in [(2, first), (5, second)]
        ]
    )
    with (
        patch.object(probe.socket, "socket", return_value=sock),
        patch.object(probe.socket, "SO_BINDTODEVICE", 25, create=True),
    ):
        if failure:
            with pytest.raises(probe.Failed, match=failure):
                probe.client_discover()
            assert len(sock.sent) == (1 if first != 67 else 2)
            return
        assert probe.client_discover() == dict.fromkeys(
            ("discover", "offer", "request", "ack", "xid", "chaddr"), 1
        )
    assert sock.bound == ("0.0.0.0", 68)
    assert len(sock.sent) == 2
    for raw, target in sock.sent:
        assert target == ("255.255.255.255", 67)
        assert raw[24:28] == b"\0" * 4
    assert probe.parse_options(sock.sent[0][0]) == {53: b"\x01"}
    assert probe.parse_options(sock.sent[1][0]) == {
        53: b"\x03",
        50: address,
        54: probe.SERVER_ID,
    }
