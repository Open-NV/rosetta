"""Replay fixed cEOS and FRR routes, prefix selections and Ethernet transport."""

import json
import socket
import struct
from hashlib import sha256
from pathlib import Path

import pytest

from lab.eos.rip.peer_worker import rip_packet
from lab.extranet import link, review, run, sonic, wire

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "fixtures/captures/extranet"


def datagram(entries):
    body = rip_packet(2, entries)
    udp = struct.pack("!HHHH", 520, 520, 8 + len(body), 0x1234) + body
    return (
        b"\x00" * 12
        + b"\x08\x00\x45\x00"
        + struct.pack("!H", 20 + len(udp))
        + b"\0\0\0\0\1\x11\0\0"
        + socket.inet_aton(wire.FRR)
        + socket.inet_aton("224.0.0.9")
        + udp
    )


def test_wire_only_finishes_pending_udp_checksum_without_changing_offers():
    frame = datagram([("203.0.113.0/25", 1), ("203.0.113.128/25", 16)])
    assert wire.classify(frame, "sonic") == "rip" and wire.classify(frame, "eos") is None
    sent = link.complete_udp(frame)
    assert sent[:40] == frame[:40] and sent[42:] == frame[42:] and sent != frame
    assert link.offers(sent) == ["203.0.113.0/25"]
    data = sent[26:34] + b"\0\x11" + sent[38:40] + sent[34:]
    assert sum(struct.unpack(f"!{len(data) // 2}H", data)) % 65535 == 0
    assert link.complete_udp(sent) == sent
    assert link.offers(datagram([("203.0.113.128/25", 1)])) == ["203.0.113.128/25"]


@pytest.mark.parametrize(
    ("offset", "data"),
    [
        (12, b"\x86\xdd"),
        (20, b"\x20"),
        (23, b"\x06"),
        (26, b"\x7f"),
        (30, b"\xc0"),
        (36, b"\0\x35"),
        (38, b"\0\1"),
        (42, b"\x03"),
        (43, b"\x01"),
    ],
)
def test_unrelated_traffic_never_enters_the_pipe(offset, data):
    original = datagram([("203.0.113.0/25", 1)])
    changed = original[:offset] + data + original[offset + len(data) :]
    assert wire.classify(changed, "sonic") is None
    assert wire.classify(original[:-1], "sonic") is None


def test_frr_requires_rip_origin_and_unique_peer():
    local = [{"dst": name, **fields} for name, fields in review.FRR_CONNECTED.items()]
    learned = {"dst": "198.51.100.1", **review.FRR_RIP["198.51.100.1"]}
    assert sonic.routes(local) == review.FRR_CONNECTED
    assert sonic.routes(local + [learned]) == review.FRR_CONNECTED | review.FRR_RIP
    for change in [
        {"protocol": "static"},
        {"dev": "Ethernet4"},
        {"gateway": "192.0.2.102"},
        {"dst": "198.51.100.2"},
        {"dst": "198.51.100.0/24"},
        {"dst": "default"},
    ]:
        with pytest.raises(ValueError):
            sonic.routes(local + [learned | change])
    with pytest.raises(ValueError):
        sonic.routes(local + [learned, learned])


def provenance(trial, expected):
    root = CAPTURES / ("trial-" + str(trial))
    raw = (root / "provenance.json").read_bytes()
    assert sha256(raw).hexdigest() == expected
    info = json.loads(raw)
    assert info["eos_image"] == run.GUEST and info["sonic_image"] == run.IMAGE
    assert info["started_utc"] < info["finished_utc"]
    for file, digest in info["artifact_sha256"].items():
        assert sha256((root / file).read_bytes()).hexdigest() == digest
    return root, info


def test_first_exchange_did_not_converge():
    root, info = provenance(1, "4acc164d46d14df4505efeec6d74f783434a70d8be7ef25a1b6f6f88db498ed5")
    review.readbacks(root, sonic.source("frr.cfg"))
    assert info["status"] == "timeout" and info["exit_code"] == 1
    assert info["learned_by"] == {"sonic": True, "eos": False}
    assert info["rip_frames"] == {"sonic": 9, "eos": 4}
    assert not (root / "observations.json").exists()
