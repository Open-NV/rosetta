"""Replay Arista and SONiC FRR on one isolated Level 2 Ethernet link."""

import json
from hashlib import sha256
from pathlib import Path

import pytest

from lab.eos.isis.peer_worker import hello
from lab.extranet import wire
from lab.extranet.isis import review, run
from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import to_openconfig

CAPTURE = Path(__file__).parents[2] / "fixtures/captures/extranet/isis"


def test_only_the_paired_system_can_send_a_matching_level_two_hello():
    frame = hello(bytes.fromhex("020000000102"), 1, True)
    assert wire.classify(frame, "sonic", "isis") == "hello"
    assert wire.classify(frame, "eos", "isis") is None
    assert wire.classify(frame, "sonic", "rip") is None
    for index in [0, 13, 14, 17, 18, 21, 25, 31, 35]:
        changed = bytearray(frame)
        changed[index] ^= 1
        assert wire.classify(bytes(changed), "sonic", "isis") is None
    assert wire.classify(frame[:-1], "sonic", "isis") is None


def test_early_sample_cannot_confirm_cost_rollback():
    evidence = (CAPTURE / "early.json").read_bytes()
    assert (
        sha256(evidence).hexdigest()
        == "95ebb186b1347152b93246b1bcf0346a55994b8ca7ec99d80eecd38f62046a9b"
    )
    early = json.loads(evidence)
    assert early["status"] == "incomplete" and early["exit_code"] == 1
    rollback = early["original"]
    assert "isis metric 45" in rollback["config"]
    assert rollback["sample"]["eos"][run.FRR]["metric"] == 75
    assert not run.converged(rollback["sample"], "original")
    assert run.converged(early["withdrawn"]["sample"], "withdrawn")


def test_withdrawing_loopback_keeps_passive_without_reactivating():
    config = json.loads((CAPTURE / "early.json").read_bytes())["withdrawn"]["config"]
    model = parse("eos", config)
    ports = model[ROOT]["interfaces"]["interface"]
    loopback = next(p for p in ports if p["name"] == "Loopback0")
    assert loopback["config"]["eos-isis-passive"] is True
    result = translate("eos", model)
    block = result.split("interface Loopback0\n")[1].split("!")[0]
    assert "isis passive" in block and "isis enable" not in block
    assert parse("eos", result) == model
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="eos")
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    with pytest.raises(ConfigError):
        parse("eos", "interface Vlan20\n isis passive\n")


def test_exchange_round_trips_and_returns_to_original_state():
    assert (
        sha256((CAPTURE / "observations.json").read_bytes()).hexdigest()
        == "78a51aea14fba9433e86eaf80e57a3229b357233dbc908b6251e1eba551b2276"
    )
    record = review.verify(CAPTURE)
    phases = record["phases"]
    assert all(run.converged(row, phase) for phase, row in phases.items())
    assert phases["original"]["eos"] == phases["learned"]["eos"]
    assert phases["original"]["frr"] == phases["learned"]["frr"]


@pytest.mark.parametrize("fault", ["stale", "default", "down", "forward", "reverse", "loss"])
def test_broken_or_incomplete_exchange_is_rejected(fault):
    record = review.verify(CAPTURE)
    phases = record["phases"]
    if fault == "stale":
        phases["withdrawn"]["frr"] = phases["learned"]["frr"]
    if fault == "default":
        phases["withdrawn"]["kernel"].append({"dst": "default", "dev": "Ethernet0"})
    if fault == "down":
        phases["withdrawn"]["neighbor_up"] = False
    if fault == "forward":
        phases["restored"]["frr"]["installed"] = False
    if fault == "reverse":
        phases["original"]["eos"][run.FRR]["nexthopAddr"] = "192.0.2.103"
    if fault == "loss":
        phases["learned"]["echo_replies"] = 2
    with pytest.raises(ValueError):
        review.measurements(record)
