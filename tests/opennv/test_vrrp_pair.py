"""Replay sanitized two-router VRRP evidence and prove its translated scopes."""

import copy
import json
from pathlib import Path

import pytest

from lab.eos.vrrp import invoke as single
from lab.eos.vrrp import pair
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import INTERFACES, IPV4, from_openconfig, to_openconfig

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "fixtures/captures/eos/vrrp-pair"
IOS = ROOT / "fixtures/portable/vrrp-v2/ios.cfg"
TRIALS = [json.loads(path.read_text()) for path in sorted(CAPTURES.glob("trial-*.json"))]
COMPLETE = TRIALS[2]


def expected_readback(index, disabled):
    lines = pair.candidate(index)
    if disabled:
        lines.insert(lines.index("interface Ethernet2"), "   " + single.STOP)
    return lines


def test_saved_trial_completeness_and_readbacks_round_trip():
    assert [pair.complete(record) for record in TRIALS] == [False, False, True]
    assert pair.complete(TRIALS[1], require_client=False)
    for record in TRIALS:
        for phase, state in record["checks"].items():
            for index, side in enumerate(pair.SIDES):
                result = state[side]
                lines = result["readback"]
                disabled = pair.PHASES[phase][index] == "no-row"
                expected = expected_readback(index, disabled)
                assert len(lines) == len(expected)
                assert set(lines) == set(expected)
                assert parse("eos", "\n".join(lines)) == parse("eos", "\n".join(expected))
                model = parse("eos", "\n".join(lines))
                rendered = translate("eos", model)
                assert parse("eos", rendered) == model


def test_pair_active_interfaces_match_ios_openconfig_eos_translation():
    ios_model = parse("ios", IOS.read_text())
    source = to_openconfig(ios_model, platform="ios")
    source_port = source[INTERFACES]["interface"][0]
    source_ipv4 = source_port["subinterfaces"]["subinterface"][0][IPV4]
    source_address = source_ipv4["addresses"]["address"][0]
    source_group = source_address["vrrp"]["vrrp-group"][0]
    assert source_address["config"]["ip"] == "192.0.2.97"
    assert source_group["config"]["priority"] == 120

    for index, (address, priority) in enumerate((("192.0.2.101", 120), ("192.0.2.97", 110))):
        tree = copy.deepcopy(source)
        port = tree[INTERFACES]["interface"][0]
        ipv4 = port["subinterfaces"]["subinterface"][0][IPV4]
        ipv4["addresses"]["address"][0]["ip"] = address
        ipv4["addresses"]["address"][0]["config"]["ip"] = address
        ipv4["addresses"]["address"][0]["vrrp"]["vrrp-group"][0]["config"]["priority"] = priority
        translated = from_openconfig(
            tree,
            platform="eos",
            interface_map={"GigabitEthernet0/1": "Ethernet1"},
            vrrp_version=2,
        )
        native = translate("eos", translated)
        assert parse("eos", native) == translated
        active = [line.strip() for line in native.splitlines() if line.strip() != "!"]
        for trial in TRIALS[1:]:
            lines = trial["checks"]["election"][pair.SIDES[index]]["readback"]
            saved = lines[lines.index("interface Ethernet1") : lines.index("interface Ethernet2")]
            assert active == [line.strip() for line in saved]


@pytest.mark.parametrize("key", ["replies", "via", "gateway_mac", "resolution", "client"])
def test_shared_client_needs_unchanged_gateway_and_correct_return_link(key):
    record = copy.deepcopy(COMPLETE)
    if key == "client":
        del record["client"]
    else:
        record["client"]["takeover"][key] = {
            "gateway_mac": "00:00:5e:00:01:2b",
            "resolution": "learned",
            "via": [2, 0],
            "replies": 1,
        }[key]
    assert not pair.complete(record)


@pytest.mark.parametrize(
    "mutation",
    [
        "missing_phase",
        "role_mismatch",
        "priority_mismatch",
        "reply_drift",
        "advertisement_drift",
        "disabled_readback",
    ],
)
def test_complete_rejects_incomplete_or_drifted_evidence(mutation):
    record = copy.deepcopy(COMPLETE)
    left = record["checks"]["election"]["left"]
    if mutation == "missing_phase":
        del record["checks"]["preemption"]
    elif mutation == "role_mismatch":
        left["before"][1][6] = "backup"
    elif mutation == "priority_mismatch":
        left["after"][1][4] = "110"
    elif mutation == "reply_drift":
        left["replies"][1] = 1
    elif mutation == "advertisement_drift":
        left["advertisements"] = 0
    else:
        disabled = record["checks"]["both-disabled"]["right"]["readback"]
        disabled.remove("   " + single.STOP)
    assert not pair.complete(record)
