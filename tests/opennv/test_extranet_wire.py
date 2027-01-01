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


def test_successful_interop_with_policy_warnings_must_still_be_flagged():
    root, meta = provenance(2, "7fffd4d3d3a8ff43ed65d0eeae9a1f4ad8fd10600da6e973bcdf2af9d61c9024")
    assert meta["status"] == "complete" and meta["exit_code"] == 0
    record = review.verify(root, run.preflight(False))
    assert record["connected"]["udp_offload"] == {"sonic": 3, "eos": 0}
    assert record["recovered"]["udp_offload"] == {"sonic": 4, "eos": 0}
    assert record["silent"]["elapsed_seconds"] == 42.9
    assert record["recovered"]["elapsed_seconds"] == 5.52


@pytest.mark.parametrize(
    ("phase", "path", "value"),
    [
        ("connected", ("second", "sonic", "198.51.100.1", "gateway"), "192.0.2.102"),
        ("recovered", ("eos", "203.0.113.0/25", "routeType"), "static"),
        ("connected", ("live_prefixes", "sonic", "203.0.113.128/25"), 1),
        ("connected", ("live_prefixes", "eos", "198.51.100.2/32"), 1),
        ("connected", ("live_prefixes", "eos", "198.51.100.1/32"), 0),
        ("silent", ("sonic", "198.51.100.1"), review.FRR_RIP["198.51.100.1"]),
        ("before", ("eos", "203.0.113.0/25"), review.EOS_RIP["203.0.113.0/25"]),
        ("recovered", ("frames", "sonic", "echo-request"), 2),
        ("connected", ("frames", "eos", "echo-reply"), 4),
        ("connected", ("echo_replies",), 0),
        ("recovered", ("udp_offload", "sonic"), 500),
        ("connected", ("elapsed_seconds",), -1),
    ],
)
def test_missing_or_contradictory_evidence_fails(phase, path, value):
    record = json.loads((CAPTURES / "trial-2/observations.json").read_bytes())
    row = record[phase]
    for key in path[:-1]:
        row = row[key]
    row[path[-1]] = value
    with pytest.raises(ValueError):
        review.measurements(record)


def test_aligned_exchange_and_recovery():
    root, meta = provenance(3, "adf75df77421069c90719451a2179ae2563074d02b61507c13d2fbe275e3a460")
    assert meta["exit_code"] == 0 and meta["status"] == "complete"
    record = review.verify(root, run.preflight(True))
    assert record["config_db_applied"] is False
    pair = ROOT / "docs/examples/extranet-eos-sonic"
    values = [(pair / name).read_text() for name in ("agreement.json", "eos.cfg", "config_db.json")]
    assert run.check_extranet(
        *values, right_frr=(root / "frr.cfg").read_text()
    ).passed_agreement_checks
    for filename in ("agreement.json", "eos.cfg", "config_db.json", "frr.conf"):
        path = pair / filename
        assert (
            sha256(path.read_bytes()).hexdigest()
            == meta["intent_sha256"][path.relative_to(ROOT).as_posix()]
        )
    assert record["connected"]["echo_replies"] + record["recovered"]["echo_replies"] == 6
    assert "198.51.100.1" not in record["silent"]["sonic"]
    assert "203.0.113.0/25" not in record["silent"]["eos"]
