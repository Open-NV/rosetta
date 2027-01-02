"""Offline checks for the bounded cEOS VM Tracer discovery trial."""

from __future__ import annotations

import hashlib
import struct

import pytest

from lab.discovery.cdp import decode as decode_cdp
from lab.discovery.cdp import encode as encode_cdp
from lab.eos.campaign.run import CampaignError
from lab.eos.vmtracer import frames, run


def frame(destination: bytes, ethertype: bytes) -> bytes:
    return destination + bytes.fromhex("020000000001") + ethertype + bytes(46)


def cdp_frame() -> bytes:
    return encode_cdp(2, 18)


def lldp_frame(ttl: int) -> bytes:
    def tlv(kind, value):
        return ((kind << 9) | len(value)).to_bytes(2, "big") + value

    body = tlv(1, bytes.fromhex("04020000000001"))
    body += tlv(2, bytes.fromhex("050445746831"))
    body += tlv(3, ttl.to_bytes(2, "big")) + b"\x00\x00"
    return frames.LLDP_DEST + bytes.fromhex("020000000001") + frames.LLDP_TYPE + body


def test_frame_classifier_recognizes_only_lldp_and_cdp_wire_headers():
    assert frames.protocol(lldp_frame(5)) == "lldp"
    assert frames.lldp_ttl(lldp_frame(5)) == 5
    assert frames.protocol(lldp_frame(0)) is None
    assert frames.protocol(cdp_frame()) == "cdp"
    assert frames.protocol(cdp_frame()[:22]) is None
    assert frames.protocol(cdp_frame()[:24] + bytes(12)) is None
    assert frames.protocol(cdp_frame()[:12] + b"\x20\x00" + cdp_frame()[14:]) is None
    assert decode_cdp(cdp_frame())["ttl"] == 18
    assert frames.protocol(bytes(60)) is None
    assert frames.protocol(frame(frames.CDP_DEST, struct.pack("!H", 0x0800))) is None
    assert frames.protocol(b"short") is None


def test_config_projection_keeps_only_selected_global_and_ethernet1_lines():
    raw = """lldp run
lldp timer 5
hostname private
interface Ethernet2
   vmtracer vmware-esx
interface Ethernet1
   vmtracer vmware-esx
   description do-not-retain
"""
    assert run.project_config(raw) == [
        "lldp run",
        "lldp timer 5",
        "interface Ethernet1",
        "vmtracer vmware-esx",
    ]


@pytest.mark.parametrize("value", [{"lldp": 0, "cdp": 0}, {"lldp": 3, "cdp": 1}])
def test_bounded_discovery_window(value):
    assert run.validate_window(value) == value


@pytest.mark.parametrize(
    "value",
    [
        {"lldp": True, "cdp": 0},
        {"lldp": 101, "cdp": 0},
        {"lldp": 1, "cdp": -1},
        {"lldp": 1, "cdp": 0, "raw": "private output"},
    ],
)
def test_window_rejects_unbounded_or_unexpected_values(value):
    with pytest.raises(CampaignError):
        run.validate_window(value)


def state(enabled=False):
    lines = [*sorted(run.GLOBAL), run.INTERFACE]
    if enabled:
        lines.append(run.VMTRACER)
    return lines


def report(activation):
    if activation == "accepted":
        names = ("before", "enabled", "removed")
        states = {"before": state(), "enabled": state(True), "removed": state()}
        summary = run.SUMMARY_ACCEPTED
    else:
        names = ("before", "after_rejection")
        states = {name: state() for name in names}
        summary = run.SUMMARY_REJECTED
    return {
        "complete": True,
        "worker_sha256": hashlib.sha256(run.OBSERVER).hexdigest(),
        "activation": activation,
        "summary": summary,
        "states": states,
        "windows": {name: {"lldp": 2, "cdp": 0} for name in names},
        "failure": None,
    }


@pytest.mark.parametrize(("activation", "expected"), [("accepted", True), ("rejected", False)])
def test_report_validation_preserves_both_outcomes(activation, expected):
    assert run.validate_report(report(activation)) is expected
    assert run.counts(report(activation)) == ((3, 3) if expected else (0, 1))


def test_report_rejects_unselected_config_or_window_keys():
    value = report("accepted")
    value["states"]["enabled"].append("username secret")
    with pytest.raises(CampaignError):
        run.validate_report(value)
    value = report("accepted")
    value["windows"]["before"]["packet_bytes"] = "private"
    with pytest.raises(CampaignError):
        run.validate_report(value)


def test_replay_negative_does_not_claim_support(tmp_path):
    import json
    from pathlib import Path

    from lab.batch import Job, case_counts

    fixture = Path(__file__).parents[2] / "fixtures/captures/eos/vmtracer"
    data = (fixture / "observations.json").read_bytes()
    meta = json.loads((fixture / "provenance.json").read_bytes())
    observed = json.loads(data)
    assert meta["capture_sha256"] == hashlib.sha256(data).hexdigest()
    assert meta["diagnostic"] == "cli_rejected" and meta["removed"] is True
    assert meta["trial"]["failed"] == 1 and observed["activation"] == "rejected"
    assert observed["windows"] == {
        "before": {"lldp": 3, "cdp": 0},
        "after_rejection": {"lldp": 2, "cdp": 0},
    }
    output = tmp_path / "captures/vmtracer"
    output.mkdir(parents=True)
    (output / "observations.json").write_bytes(data)
    assert case_counts(Job("eos", ("vmtracer",)), tmp_path) == {"passed": 0, "failed": 1}
    observed["windows"]["before"]["lldp"] = 0
    with pytest.raises(CampaignError):
        run.counts(observed)


def test_actual_worker_accepts_only_valid_cdp_frames():
    scope = {"__name__": "peer", "__package__": None}
    exec(compile(run.OBSERVER, "observer", "exec"), scope)
    for version in (1, 2):
        raw = encode_cdp(version, 18)
        assert scope["protocol"](raw) == "cdp"
        assert scope["protocol"](raw[:30]) is None
        assert scope["protocol"](raw[:28] + bytes([raw[28] ^ 1]) + raw[29:]) is None
