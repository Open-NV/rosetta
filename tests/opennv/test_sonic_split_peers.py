"""Check optional FRR operational evidence without disclosing a peer's address."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, sonic_split
from opennv_rosetta.cli import main

EXAMPLE = Path(__file__).resolve().parents[2] / "examples/sonic-split-filters"
FILES = sonic_split.read_directory(EXAMPLE)
DAEMONS = "zebra mgmtd bgpd"


def summary():
    return {
        addr: {
            "remoteAs": 64513,
            "bgpState": "Established",
            "addressFamilyInfo": {af: {"acceptedPrefixCounter": 1, "sentPrefixCounter": 1}},
        }
        for addr, af in (("192.0.2.1", "ipv4Unicast"), ("2001:db8:12::1", "ipv6Unicast"))
    }


def check(peers):
    return sonic_split.check(FILES, startup=FILES, running=FILES, daemons=DAEMONS, neighbors=peers)


def test_optional_neighbor_input_is_distinct_from_configuration_equality():
    assert "neighbors" not in check(None)
    assert check({})["issues"] == ["ipv4-unicast-neighbor-missing", "ipv6-unicast-neighbor-missing"]
    with pytest.raises(ConfigError):
        check([])
    peers = summary()
    result = check(peers)
    assert result["passed_known_checks"]
    assert result["neighbors"] == {
        "ipv4-unicast": {"configured": 1, "established": 1, "accepted": 1, "sent": 1},
        "ipv6-unicast": {"configured": 1, "established": 1, "accepted": 1, "sent": 1},
    }
    peers["192.0.2.1"]["addressFamilyInfo"]["ipv4Unicast"]["acceptedPrefixCounter"] = 0
    # No minimum prefix count was requested. An intentional withdrawal is valid.
    assert check(peers)["neighbors"]["ipv4-unicast"]["accepted"] == 0
    assert check(peers)["passed_known_checks"]


@pytest.mark.parametrize(
    ("changes", "issue"),
    [
        ({"remoteAs": 64555}, "remote-as-different"),
        ({"remoteAs": "64513"}, "remote-as-different"),
        ({"bgpState": "Idle"}, "neighbor-down"),
        ({"addressFamilyInfo": []}, "family-missing"),
        ({"addressFamilyInfo": {"ipv4Unicast": {}}}, "family-missing"),
        ({"addressFamilyInfo": {"ipv6Unicast": {}}}, "prefix-count-unavailable"),
    ],
)
def test_evidence_must_correspond_to_the_activated_unicast_family(changes, issue):
    peers = summary()
    peers["2001:db8:12::1"].update(changes)
    result = check(peers)
    assert result["issues"] == ["ipv6-unicast-" + issue]
    assert not result["passed_known_checks"]


@pytest.mark.parametrize("value", [-1, True, "0", 2**32, 1.2, None])
def test_invalid_counters_are_unavailable(value):
    peers = summary()
    peers["192.0.2.1"]["addressFamilyInfo"]["ipv4Unicast"]["acceptedPrefixCounter"] = value
    assert check(peers)["issues"] == ["ipv4-unicast-prefix-count-unavailable"]


def test_cli_detects_blocked_session_without_exposing_operational_data(
    tmp_path, monkeypatch, capsys
):
    data = tmp_path / "neighbors.json"
    daemons = tmp_path / "daemons.txt"
    daemons.write_text(DAEMONS)
    args = [
        "rosetta",
        "check-sonic-split",
        EXAMPLE,
        "--startup",
        EXAMPLE,
        "--running",
        EXAMPLE,
        "--daemons",
        daemons,
        "--neighbors",
        data,
    ]
    monkeypatch.setattr(sys, "argv", list(map(str, args)))
    peers = summary()
    data.write_text(json.dumps(peers))
    main()
    assert json.loads(capsys.readouterr().out)["passed_known_checks"]
    info = peers["192.0.2.1"]["addressFamilyInfo"]["ipv4Unicast"]
    info.update(
        {
            "inboundEbgpRequiresPolicy": "private inbound explanation",
            "outboundEbgpRequiresPolicy": "private outbound explanation",
            "acceptedPrefixCounter": 0,
            "sentPrefixCounter": 0,
        }
    )
    data.write_text(json.dumps(peers))
    with pytest.raises(SystemExit) as exc:
        main()
    output = capsys.readouterr().out
    assert exc.value.code == 1
    assert json.loads(output)["issues"] == [
        "ipv4-unicast-inbound-policy-required",
        "ipv4-unicast-outbound-policy-required",
    ]
    assert not any(value in output for value in ("private", "192.0.2.", "2001:db8:", "64513"))
    for invalid in ("null", "[]", "{", '{"peer": {}, "peer": {}}'):
        data.write_text(invalid)
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == 2
        assert str(data) not in capsys.readouterr().err
