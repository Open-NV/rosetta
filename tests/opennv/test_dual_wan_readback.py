"""Pin what the isolated IOS XE router did, separately from a future run's outcome."""

import hashlib
import json
import sys

import pytest

from lab.c8000v import dual_wan_peer as peer
from lab.c8000v.replay_dual_wan import SOURCE, main, verify
from opennv_rosetta import ConfigError

TRIAL = SOURCE.parents[2] / "fixtures/captures/iosxe/c8000v-dual-wan/trial-1"
CLI = TRIAL / "filtered.txt"
PACKETS = TRIAL / "dual-wan.json"


def test_replay_links_the_original_input_to_the_returned_configuration_and_flows():
    capture, traffic = CLI.read_bytes(), PACKETS.read_bytes()
    meta = json.loads((TRIAL / "provenance.json").read_bytes())
    assert meta["removed"] and meta["resources"]["network"] == "none"
    assert meta["mode"] == "dual-wan" and meta["release"] == "17.18.5"
    assert (
        meta["runner_sha256"][meta["candidate"]] == hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    )
    assert meta["filtered_sha256"] == hashlib.sha256(capture).hexdigest()
    assert meta["observations_sha256"] == hashlib.sha256(traffic).hexdigest()
    observed = verify(capture, traffic)
    assert observed == (TRIAL / "running-readback.cfg").read_text()
    assert len(observed.splitlines()) == meta["selected_lines"] == 24
    before, down, restored = peer.replay(traffic, capture)["phases"]
    assert [p["primary"] for p in (before, down, restored)] == ["up", "down", "up"]
    assert [p["distance"] for p in (before, down, restored)] == [1, 200, 1]
    first, second = "198.51.100.1", "203.0.113.1"
    assert [
        (row["session"], row["exit"], row["address"], row["port"], row["result"])
        for phase in (before, down, restored)
        for row in phase["exchanges"]
    ] == [
        (0, 0, first, 5062, "returned"),
        (0, 0, first, 5062, "returned"),
        (1, 2, second, 5062, "returned"),
        (0, 2, first, 5062, "return-link-down"),
        (1, 2, second, 5062, "returned"),
        (2, 0, first, 5063, "returned"),
        (1, 0, second, 5062, "returned"),
        (0, 0, first, 5062, "returned"),
        (2, 0, first, 5063, "returned"),
    ]


def test_report_shows_exit_separately_from_translated_source(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["replay_dual_wan", str(CLI), str(PACKETS)])
    main()
    text = capsys.readouterr().out
    assert "failed client-port=45000 exit=backup source=198.51.100.1:5062 return-link-down" in text
    assert "restored client-port=45001 exit=primary source=203.0.113.1:5062 returned" in text


@pytest.mark.parametrize(
    "first,second",
    [
        (b" no snmp trap link-status", b" no logging event link-status"),
        (b" match interface GigabitEthernet1", b" match interface GigabitEthernet3"),
    ],
)
def test_moving_a_setting_between_wans_breaks_replay(first, second):
    candidate, separator, readback = CLI.read_bytes().partition(b"Allowlisted lines matched")
    assert first in readback and second in readback
    swapped = readback.replace(first, b"@@").replace(second, first).replace(b"@@", second)
    with pytest.raises(ConfigError):
        verify(candidate + separator + swapped, PACKETS.read_bytes())


@pytest.mark.parametrize(
    "field,value",
    [
        ("exit", 0),
        ("exit", False),
        ("address", "203.0.113.1"),
        ("address", "192.0.2.21"),
        ("port", 5063),
        ("result", "returned"),
        ("reply", "0" * 64),
        ("wait_seconds", -1),
    ],
)
def test_an_old_flow_cannot_be_relabelled_or_given_a_reply_on_a_failed_link(field, value):
    report = json.loads(PACKETS.read_bytes())
    report["phases"][1]["exchanges"][1][field] = value
    with pytest.raises(ValueError):
        peer.replay(peer.edge.encode(report), CLI.read_bytes())


@pytest.mark.parametrize(
    "field,value",
    [
        ("complete", False),
        ("readback_sha256", "0" * 64),
        ("phases", []),
    ],
)
def test_incomplete_or_unrelated_runs_fail_replay(field, value):
    report = json.loads(PACKETS.read_bytes())
    report[field] = value
    with pytest.raises(ValueError):
        peer.replay(peer.edge.encode(report), CLI.read_bytes())
