"""Verify the EOS switch's stored hierarchy and compare two independent leaves."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

from lab.eos.campaign.run import filter_readback
from lab.eos.campaign.validate_report import validate_report
from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.cli import main
from opennv_rosetta.peer_check import check_pair

BASE = Path(__file__).parents[2]
LEAVES = [BASE / f"examples/eos-esi-leaf-{side}.cfg" for side in "ab"]
A, B = [path.read_text() for path in LEAVES]
FIRST = "0000:0000:0000:0000:0010"
ACTOR = "0200.0000.0010"
TARGET = "02:00:00:00:00:10"
PREFERENCE = "designated-forwarder election algorithm preference"


def test_cli_matches_segments_across_different_ports_and_local_preferences(monkeypatch, capsys):
    cases = json.loads((BASE / "fixtures/research/eos.json").read_bytes())
    for path in LEAVES:
        assert next(c["native"] for c in cases if c["id"] == path.stem) == path.read_text()
    monkeypatch.setattr(sys, "argv", ["rosetta", "check-pair", "eos", *map(str, LEAVES)])
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["passed_pair_checks"] and not result["issues"]
    assert set(result["reviews"]) == {
        "fabric-underlay-and-forwarding-review-required",
        "lacp-peer-and-platform-review-required",
        "eos-esi-election-and-failover-review-required",
    }


@pytest.mark.parametrize(
    "original, replacement, issue",
    [
        (FIRST, FIRST[:-1] + "a", "eos-esi-identifier-mismatch"),
        (TARGET, TARGET[:-1] + "a", "eos-esi-import-target-mismatch"),
        (ACTOR, "0200.0000.abcd", "eos-esi-lacp-actor-mismatch"),
        ("vlan 120\n!", "vlan 140\n!", "eos-esi-service-vlans-incomplete"),
        ("access vlan 120", "access vlan 130", "eos-esi-service-mismatch"),
        ("allowed vlan 120,130", "allowed vlan 130", "eos-esi-service-mismatch"),
        ("mode active", "mode passive", "insufficient-active-lacp-members"),
        (
            "no shutdown\n channel-group",
            "shutdown\n channel-group",
            "insufficient-active-lacp-members",
        ),
        (
            "no shutdown\n switchport",
            "shutdown\n switchport",
            "eos-esi-expected-enabled-switchport",
        ),
        (" redundancy single-active\n", "\n", "eos-esi-redundancy-mismatch"),
        (" dont-preempt", "", "eos-esi-election-policy-mismatch"),
        (f"  {PREFERENCE} 5000 dont-preempt\n", "", "eos-esi-election-policy-mismatch"),
        (FIRST, "auto lacp", "eos-esi-learned-identifier-required"),
    ],
)
def test_mismatch_reports_the_problem_without_device_data(original, replacement, issue):
    assert original in B
    other = B.replace(original, replacement)
    for left, right in ((A, other), (other, A)):
        result = check_pair("eos", left, right)
        assert issue in result.issues and not result.passed_pair_checks
        for value in (FIRST, ACTOR, TARGET, "Ethernet1", "Port-Channel"):
            assert value not in repr(result)


def test_both_leaves_missing_the_same_lacp_information_do_not_pass():
    for original, replacement, issue in (
        (FIRST, "auto lacp", "eos-esi-learned-identifier-required"),
        (" lacp system-id " + ACTOR + "\n", "", "eos-esi-lacp-system-id-missing"),
        (FIRST, "0000:0000:0000:0000:0000", "eos-esi-reserved-identifier"),
    ):
        pair = [side.replace(original, replacement) for side in (A, B)]
        assert issue in check_pair("eos", *pair).issues


def test_case_insensitive_identity_and_aggregate_service():
    a, b = [side.replace("0010", "00ab").replace(TARGET, "02:00:00:00:ab:cd") for side in (A, B)]
    b = b.replace("00ab", "00AB").replace("ab:cd", "AB:CD")
    assert check_pair("eos", a, b).passed_pair_checks
    assert (
        "eos-esi-lacp-actor-mismatch"
        in check_pair("eos", "lacp system-priority 128\n" + a, b).issues
    )


def test_mixed_roles_fail_even_when_one_peer_is_otherwise_valid():
    mlag = next(
        row["native"]
        for row in json.loads((BASE / "fixtures/hardware/eos.json").read_bytes())
        if row["id"] == "eos-ethernet-pair-a"
    )
    for pair in ((A, mlag), (mlag, B)):
        assert "eos-esi-mlag-peer-mismatch" in check_pair("eos", *pair).issues


def test_service_bindings_match_by_vlan_and_exclude_local_vtep_addresses():
    def overlay(address, text):
        return text + (
            f"interface Loopback1\n ip address {address}/32\n!\n"
            "interface Vxlan1\n vxlan source-interface Loopback1\n"
            " vxlan vlan 120 vni 10120\n vxlan vlan 130 vni 10130\n!\n"
        )

    left, right = overlay("192.0.2.1", A), overlay("192.0.2.2", B)
    assert check_pair("eos", left, right).passed_pair_checks
    for replacement, issue in (
        (" vxlan vlan 130 vni 20230\n", "eos-esi-service-mismatch"),
        ("", "eos-esi-vni-bindings-incomplete"),
    ):
        other = right.replace(" vxlan vlan 130 vni 10130\n", replacement)
        assert issue in check_pair("eos", left, other).issues


@pytest.mark.parametrize(
    "bad",
    ["0000.0000.0000", "0100.0000.0001", "ffff.ffff.ffff", "00:00:ab:cd:ef:20", ACTOR + "\n exit"],
)
def test_actor_validation_for_both_native_and_structured_inputs(bad):
    data = parse("eos", A)
    interfaces = data[ROOT]["interfaces"]["interface"]
    next(row["config"]["lacp"] for row in interfaces if "lacp" in row["config"])["system-id"] = bad
    with pytest.raises(ConfigError):
        translate("eos", data)
    if "\n" not in bad:
        with pytest.raises(ConfigError):
            parse("eos", A.replace(ACTOR, bad))


@pytest.mark.parametrize(
    "platform,port",
    [
        ("eos", "Ethernet4"),
        ("ios", "Port-Channel1"),
        ("iosxe", "Port-Channel1"),
        ("nxos", "port-channel1"),
    ],
)
def test_actor_is_only_in_the_eos_port_channel_profile(platform, port):
    with pytest.raises(ConfigError):
        parse(platform, f"interface {port}\n lacp system-id {ACTOR}\n")


@pytest.mark.parametrize(
    "setting",
    [
        {"auto-lacp": [None]},
        {"df-preference": -1},
        {"df-preference": 65536},
        {"df-preference": True},
        {"dont-preempt": [None]},
        {"df-preference": 3, "dont-preempt": False},
    ],
)
def test_ambiguous_or_invalid_election_fields_fail_closed(setting):
    data = parse("eos", A)
    data[ROOT]["eos-vxlan"]["ethernet-segment"][0].update(setting)
    with pytest.raises(ConfigError):
        translate("eos", data)


@pytest.mark.parametrize(
    "bad",
    [
        A.replace("0000:0000:0000:0000:0050", "auto lacp"),
        A.replace(FIRST, FIRST + "\n  identifier auto lacp"),
        A.replace("10000 dont-preempt", "65536"),
        A.replace("10000 dont-preempt", "1\n  " + PREFERENCE + " 2"),
        A.replace(" lacp system-id", " lacp system-id " + ACTOR + "\n lacp system-id"),
    ],
)
def test_bad_native_segment_is_rejected(bad):
    with pytest.raises(ConfigError):
        parse("eos", bad)


def test_replay_preserves_the_failed_prompt_and_checks_the_corrected_scope():
    trials = []
    for index in (1, 2):
        directory = BASE / f"fixtures/captures/eos/esi/trial-{index}"
        path = directory / "report.json"
        meta = json.loads((directory / "provenance.json").read_bytes())
        assert hashlib.sha256(path.read_bytes()).hexdigest() == meta["artifacts"][path.name]
        validate_report(path)
        trials.append(json.loads(path.read_bytes())["cases"])
    initial, final = trials
    assert len(initial) == 6 and initial[2]["status"] == "prompt_mismatch"
    assert initial[2]["failed_command"] == "lacp system-id 0200.0000.0020"
    assert len(final) == 8 and all(case["status"] == "passed" for case in final)
    stored = "\n".join(final[2]["readback"]) + "\n"
    assert filter_readback(stored, initial[2]["expected_readback"])[1] == initial[2]["missing"]
    for case in final:
        lines = case["readback"]
        if case["id"].startswith("forwarder-preference-"):
            # These two captures are deltas to Po50. Replay alongside its captured
            # identifier, redundancy mode and import target, without inventing any.
            lines = [line for line in final[5]["readback"] if PREFERENCE not in line] + lines[-1:]
        data = parse("eos", "\n".join(lines) + "\n")
        assert parse("eos", translate("eos", data)) == data
        if case["id"].startswith("forwarder-preference-"):
            segment = data[ROOT]["eos-vxlan"]["ethernet-segment"][0]
            assert segment["df-preference"] == int(case["id"].split("-")[-1])
            assert "dont-preempt" not in segment
