"""Check mixed static and overload NAT across the two isolated VRFs."""

import hashlib
import json

import pytest

from lab.c8000v import edge_peer as edge
from lab.c8000v import vrf_mixed_peer as peer
from lab.c8000v.replay import INPUT, OUTPUT
from lab.c8000v.replay_vrf_mixed import SOURCE, verify
from opennv_rosetta import ConfigError, check_nat_flows

CASES = {
    row["id"]: row["native"]
    for row in json.loads((SOURCE.parents[2] / "fixtures/research/iosxe.json").read_text())
    if row["id"] == "iosxe-vrf-static-plus-overload"
}
LINES = SOURCE.read_text().splitlines()
HEADER = "\n".join(
    [
        INPUT,
        "configure terminal",
        LINES[0],
        "no logging console",
        *("exit" if line == "!" else line.strip() for line in LINES[1:]),
        "end",
        "terminal length 0",
        OUTPUT,
        "",
    ]
)
BODY = "\n".join(line for line in LINES if line not in {"!", " no shutdown"}) + "\n"
PORTS = [5062, 5063]
CONTROLS = ["untranslated", "untranslated"]


def report(capture, ports=PORTS, controls=CONTROLS):
    return peer.expected(ports, controls, capture)


def packet_bytes(capture, ports=PORTS, controls=CONTROLS):
    return edge.encode(report(capture, ports, controls))


def test_mixed_trial_replays_filtered_cli_and_bound_packet_observations():
    assert CASES["iosxe-vrf-static-plus-overload"] == SOURCE.read_text()
    capture = (HEADER + BODY).encode()
    traffic = packet_bytes(capture)
    assert verify(capture, traffic) == BODY
    assert peer.replay(traffic, capture) == report(capture)


@pytest.mark.parametrize(
    "before,after",
    [
        ("192.0.2.21 198.51.100.21", "198.51.100.21 192.0.2.21"),
        ("192.0.2.21 198.51.100.21 vrf BLUE", "192.0.2.21 198.51.100.22 vrf BLUE"),
        ("198.51.100.22 vrf GREEN", "198.51.100.22 vrf BLUE"),
        ("0.0.0.127", "0.0.0.255"),
        ("0.0.0.127", "0.0.0.63"),
        ("interface GigabitEthernet1.10", "interface GigabitEthernet1.11"),
    ],
)
def test_cli_drift_is_rejected_even_with_rebound_packet_report(before, after):
    assert before in BODY
    changed_body = BODY.replace(before, after, 1)
    changed_capture = (HEADER + changed_body).encode()
    rebound = packet_bytes(changed_capture)
    with pytest.raises(ConfigError):
        verify(changed_capture, rebound)


def test_packet_report_is_bound_to_the_original_readback():
    capture = (HEADER + BODY).encode()
    traffic = packet_bytes(capture)
    changed = capture.replace(b"198.51.100.21", b"198.51.100.24", 1)
    with pytest.raises((ConfigError, ValueError)):
        verify(changed, traffic)


def test_equal_pat_ports_are_rejected():
    capture = (HEADER + BODY).encode()
    with pytest.raises(ValueError):
        peer.expected([5062, 5062], CONTROLS, capture)


@pytest.mark.parametrize("fault", ["altered", "omitted"])
def test_changed_or_missing_delivery_records_are_rejected(fault):
    capture = (HEADER + BODY).encode()
    data = json.loads(packet_bytes(capture))
    if fault == "altered":
        data["observed"][0] = "altered packet record"
    else:
        data["observed"].pop()
    with pytest.raises(ValueError):
        peer.replay(edge.encode(data), capture)


def test_recorded_mixed_traffic_and_configured_selection_agree():
    base = SOURCE.parents[2]
    folder = base / "fixtures/captures/iosxe/c8000v-vrf-mixed/trial-1"
    meta = json.loads((folder / "provenance.json").read_text())
    capture = (folder / "filtered.txt").read_bytes()
    raw = (folder / "vrf-mixed.json").read_bytes()
    assert meta["mode"] == "vrf-mixed" and meta["result"] == "matched"
    assert meta["removed"] and meta["runner_exit"] == 0 and meta["lan_ctrl_vlan"] == "off"
    assert meta["selected_lines"] == 31
    assert (
        hashlib.sha256(SOURCE.read_bytes()).hexdigest() == meta["runner_sha256"][meta["candidate"]]
    )
    assert hashlib.sha256(capture).hexdigest() == meta["filtered_sha256"]
    assert hashlib.sha256(raw).hexdigest() == meta["observations_sha256"]
    saved = verify(capture, raw)
    assert saved == (folder / "running-readback.cfg").read_text()
    traffic = peer.replay(raw, capture)
    assert traffic["ports"] == [5062, 5063]  # Captured values are specific to this boot.
    assert traffic["controls"] == ["untranslated", "untranslated"]
    assert len(traffic["observed"]) == 14
    flows = (base / "examples/iosxe-nat-vrf-mixed-flows.json").read_text()
    report = check_nat_flows("iosxe", saved, flows)
    assert report == check_nat_flows("iosxe", SOURCE.read_text(), flows)
    assert report["passed_known_checks"]
    assert [row["actual"] for row in report["results"]] == [
        "static",
        "static",
        "interface-overload",
        "no-match",
    ] * 2
    for row in report["results"]:
        if row["actual"] == "no-match":
            assert "without translation" in row["review"]
        else:
            assert "review" not in row
