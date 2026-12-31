import importlib.util
import struct
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[2] / "lab/eos/dhcp_client/worker.py"
spec = importlib.util.spec_from_file_location("dhcp_client_worker", PATH)
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)

MAC = bytes.fromhex("02000000a502")
SERVER = worker.SERVER_IP
XID = 0x524F5300


def client_packet(kind, *, xid=XID, mac=MAC, server=SERVER, address=None, padding=b""):
    opts = padding + b"\x35\x01" + bytes((kind,))
    if server is not None:
        opts += b"\x36\x04" + server
    if address is not None:
        opts += b"\x32\x04" + address
    opts += b"\xff"
    bootp = (
        struct.pack(
            "!BBBBIHH4s4s4s4s16s64s128s",
            1,
            1,
            6,
            0,
            xid,
            0,
            0x8000,
            b"\0" * 4,
            b"\0" * 4,
            b"\0" * 4,
            b"\0" * 4,
            mac + b"\0" * 10,
            b"\0" * 64,
            b"\0" * 128,
        )
        + worker.MAGIC
        + opts
    )
    udp = struct.pack("!HHHH", 68, 67, 8 + len(bootp), 0) + bootp
    ip = struct.pack(
        "!BBHHHBBH4s4s",
        0x45,
        0,
        20 + len(udp),
        7,
        0,
        64,
        17,
        0,
        b"\0" * 4,
        worker.BROADCAST_IP,
    )
    ip = ip[:10] + struct.pack("!H", worker.checksum(ip)) + ip[12:]
    return b"\xff" * 6 + mac + b"\x08\x00" + ip + udp


class FakeSocket:
    def __init__(self, frames):
        self.frames = list(frames)
        self.sent = []

    def recv(self, size):
        return self.frames.pop(0)

    def send(self, frame):
        self.sent.append(frame)


def test_valid_discover_request_gets_offer_and_ack_with_valid_ip_checksum(monkeypatch):
    offer = worker.lease(0)
    fake = FakeSocket(
        [
            client_packet(1),
            client_packet(3, address=offer),
        ]
    )
    monkeypatch.setattr(worker, "LISTEN_SECONDS", 0.05)
    monkeypatch.setattr(
        worker.select,
        "select",
        lambda sockets, *_: ([fake], [], []) if fake.frames else ([], [], []),
    )
    counts = worker.run(0, fake, b"\x02\x00\x00\x00\xa5\x03")
    assert counts == {"discover": 1, "offer": 1, "request": 1, "ack": 1, "decline": 0}
    assert len(fake.sent) == 2
    for frame in fake.sent:
        assert len(frame[42:]) >= 300
        assert frame[42 + 16 : 42 + 20] == offer
        assert frame[42 + 24 : 42 + 28] == bytes(4)
        assert worker.checksum(frame[14:34]) == 0
        assert frame[14 + 16 : 14 + 20] == worker.BROADCAST_IP
        assert frame[12:14] == b"\x08\x00"


@pytest.mark.parametrize(
    "request_frame",
    [
        client_packet(3, xid=XID + 1),
        client_packet(3, xid=XID + 1, address=worker.lease(0)),
        client_packet(3, mac=b"\x02\x00\x00\x00\xa5\x09", address=worker.lease(0)),
        client_packet(3, server=b"\xc0\x00\x02\x02", address=worker.lease(0)),
        client_packet(3, address=worker.lease(1)),
    ],
)
def test_request_must_match_server_address_and_observed_identity(monkeypatch, request_frame):
    fake = FakeSocket([client_packet(1), request_frame])
    monkeypatch.setattr(worker, "LISTEN_SECONDS", 0.05)
    monkeypatch.setattr(
        worker.select,
        "select",
        lambda sockets, *_: ([fake], [], []) if fake.frames else ([], [], []),
    )
    counts = worker.run(0, fake, b"\x02\x00\x00\x00\xa5\x03")
    assert counts["offer"] == 1
    assert counts["ack"] == 0


def test_option_parser_skips_padding_and_rejects_malformed_or_duplicate_options():
    parsed = worker.parse_client(client_packet(1, padding=b"\0\0"))
    assert parsed == {"type": 1, "xid": XID, "chaddr": MAC, "server": SERVER, "requested": None}
    assert worker.options(b"\x35\x01\x01\x35\x01\x03") is None
    assert worker.options(b"\x35\x04\x01") is None


def test_replies_contain_only_minimal_lease_options_and_no_client_payload():
    frame = worker.reply_packet(b"\x02\0\0\0\xa5\x03", MAC, XID, worker.lease(1), 2)
    opts = worker.options(frame[42 + 240 :])
    assert opts == {53: b"\x02", 54: SERVER, 51: b"\0\0\x01\x2c", 1: b"\xff\xff\xff\0"}


def test_preflight_requires_docker_flag_and_all_four_veth_pairs(monkeypatch):
    monkeypatch.setenv("ROSETTA_EOS_DHCP_CLIENT", "1")
    monkeypatch.setattr(Path, "is_file", lambda path: str(path) == "/.dockerenv")
    pairs = {0: "labmgmt0", 1: "labdata0", 2: "labaccess2", 3: "labaccess3"}
    monkeypatch.setattr(worker, "interface_pair", lambda number, peer: pairs[number] == peer)
    worker.preflight()
    pairs[2] = "other"
    with pytest.raises(ValueError, match="preflight"):
        worker.preflight()
    monkeypatch.setenv("ROSETTA_EOS_DHCP_CLIENT", "0")
    with pytest.raises(ValueError, match="preflight"):
        worker.preflight()


def test_responder_binds_only_the_peer_after_preflight(monkeypatch):
    events = []

    class Listener:
        def setsockopt(self, *args):
            events.append(args)

        def bind(self, pair):
            events.append(pair)

        def close(self):
            events.append("closed")

    monkeypatch.setattr(worker, "preflight", lambda: events.append("preflight"))
    monkeypatch.setattr(Path, "read_text", lambda self: "02:00:00:00:a5:03")
    monkeypatch.setattr(worker.socket, "socket", lambda *args: events.append(args) or Listener())
    monkeypatch.setattr(worker, "run", lambda stage, sock, local: events.append(stage))
    worker.serve(1)
    assert events == [
        "preflight",
        (worker.AF_PACKET, worker.socket.SOCK_RAW, 0),
        (263, 23, 1),
        ("labaccess2", 3),
        1,
        "closed",
    ]
    with pytest.raises(ValueError, match="stage"):
        worker.serve(2)
