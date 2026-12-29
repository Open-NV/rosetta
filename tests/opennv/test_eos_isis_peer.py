"""Raw packet projections and archived evidence for the private Ethernet IS-IS link."""

import hashlib
import json
import struct
from pathlib import Path

import pytest

from lab.eos.isis import invoke
from lab.eos.isis import peer_worker as worker
from lab.eos.peer.invoke import CheckError
from opennv_rosetta import parse, translate

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "fixtures/captures/eos/isis"


def table(rows):
    return json.dumps(
        {"vrfs": {"default": {"isisInstances": {"EOS-ISIS-LAB": {"neighbors": rows}}}}}
    )


def test_neighbor_projection_excludes_wrong_router_and_link():
    assert not invoke.project(table({}))
    row = {"adjacencies": [{"interfaceName": "Ethernet1", "state": "up"}]}
    assert invoke.project(table({"0000.0000.0102": row}))
    for bad in (
        "{}",
        "invalid",
        table([]),
        table({"unexpected": row}),
        table({invoke.SYSTEM: {"adjacencies": []}}),
        table({invoke.SYSTEM: {"adjacencies": row["adjacencies"] * 2}}),
    ):
        with pytest.raises(CheckError):
            invoke.project(bad)
    for item in (
        {"interfaceName": "Ethernet3", "state": "up"},
        {"interfaceName": "Ethernet1", "state": "init"},
    ):
        with pytest.raises(CheckError):
            invoke.project(table({invoke.SYSTEM: {"adjacencies": [item]}}))


def packet(state=0, local=102):
    area = bytes.fromhex("0104034900018101cc8404c0000265")
    three_way = struct.pack("!BI", state, 417)
    if state != 2:
        three_way += bytes.fromhex("000000000102") + struct.pack("!I", local)
    fields = area + bytes([240, len(three_way)]) + three_way
    pdu = (
        bytes.fromhex("831401001101000002000000000101001e")
        + struct.pack("!HB", 20 + len(fields), 15)
        + fields
    )
    return (
        bytes.fromhex("09002b000005020000000001")
        + struct.pack("!H", len(pdu) + 3)
        + bytes.fromhex("fefe03")
        + pdu
    )


def test_handshake_requires_reciprocal_identifiers_and_lengths():
    for state in range(3):
        assert worker.receive(packet(state)) == (state, 417)
    for invalid in (
        packet(0, 101),
        packet()[:-1],
        packet() + b"\0",
        packet(3),
        packet().replace(bytes.fromhex("c0000265"), bytes.fromhex("c0000264")),
    ):
        with pytest.raises(ValueError):
            worker.receive(invalid)
    frame = worker.hello(bytes.fromhex("020000000002"), 417, True)
    assert len(frame) == 1514
    assert frame[:6] == bytes.fromhex("09002b000005")
    assert frame[12:17] == bytes.fromhex("05dcfefe03")
    assert frame[26:37] == bytes.fromhex("000000000102000905d966")
    assert bytes.fromhex("f00f0000000066000000000101000001a1") in frame
    assert worker.receive(frame) is None


@pytest.mark.parametrize("trial", [1, 2])
def test_replay_whole_isis_readback(trial):
    source = DATA / f"trial-{trial}.json"
    config = json.loads(source.read_bytes())
    assert config["case_set_id"] == invoke.NAME and all(
        c["status"] == "passed" for c in config["cases"]
    )
    native = "".join("\n".join(c["readback"]) + "\n" for c in config["cases"])
    device = parse("eos", native)
    process = device["opennv-rosetta:device"]["routing"]["isis-process"][0]
    assert process["interface"] == [
        {"name": "Ethernet1", "enabled": True, "metric": 45, "network-type": "point-to-point"}
    ]
    assert parse("eos", translate("eos", device)) == device
    if trial == 1:
        assert not (DATA / "neighbor-1.json").exists()
        return
    report = json.loads((DATA / "neighbor-2.json").read_bytes())
    assert report["config_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    assert report["worker_sha256"] == hashlib.sha256(Path(worker.__file__).read_bytes()).hexdigest()
    assert report["checks"] == {
        "level": 2,
        "interface": "Ethernet1",
        "peer_system_id": "0000.0000.0102",
        "peer_hold_seconds": 9,
        "eos_three_way": ["down", "up"],
        "eos_neighbor_up": [False, True, True, False],
        "carrier_up_at_silence_and_after_expiry": True,
    }
    assert report["network_mode"] == "none" and report["peer_namespace"] == "rosetta-peer"
    assert report["data_forwarding_asserted"] is report["raw_cli_retained"] is False
