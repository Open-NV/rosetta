"""Pair the four-VRF router configuration with TCP observations from the same run."""

import hashlib
import json

import pytest

from lab.c8000v import vrf_tcp_peer as peer
from lab.c8000v.replay import INPUT, OUTPUT
from lab.c8000v.replay_vrf_tcp import SOURCE, verify
from opennv_rosetta import ConfigError, check_device, parse, translate

BASE = SOURCE.parents[2]
LINES = SOURCE.read_text().splitlines()
BODY = "\n".join(line for line in LINES if line not in {"!", " no shutdown"}) + "\n"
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
CAPTURE = (HEADER + BODY).encode()


def simulated_report(capture):
    ports = {10: 5000, 20: 5001, 30: 5000, 40: 5000}
    report = peer.initial(capture)
    report.update(
        complete=True,
        bindings=peer.bindings(list(ports.values())),
        arp_confirmed=[0, 10, 20, 30, 40],
        observed=[[v, step, peer.target(v, step, ports[v])] for v, step in peer.ORDER],
    )
    return report


def test_saved_config_matches_lab_and_roundtrips():
    records = json.loads((BASE / "fixtures/research/iosxe.json").read_text())
    (case,) = (r for r in records if r["id"] == "iosxe-vrf-tcp-pool-overlap")
    assert case["native"] == SOURCE.read_text()
    text = translate("iosxe", parse("iosxe", case["native"]))
    assert check_device("iosxe", case["native"], readback=text).passed_offline_checks
    assert verify(CAPTURE, peer.edge.encode(simulated_report(CAPTURE))) == BODY


@pytest.mark.parametrize("change", ["pool", "vrf", "gateway", "repeated", "inside", "input"])
def test_configuration_drift_cannot_be_hidden_by_rebinding_the_report(change):
    bad = BODY
    if change == "pool":
        bad = bad.replace("pool P30 vrf RED", "pool P40 vrf RED")
    if change == "vrf":
        bad = (
            bad.replace("forwarding RED", "forwarding tmp")
            .replace("forwarding YELLOW", "forwarding RED")
            .replace("forwarding tmp", "forwarding YELLOW")
        )
    if change == "gateway":
        bad = bad.replace("198.51.100.10 global", "198.51.100.10", 1)
    if change == "repeated":
        bad += BODY.splitlines()[-1] + "\n"
    if change == "inside":
        bad = bad.replace(" ip nat inside\n", " ip nat outside\n", 1)
    header = HEADER.replace("P30", "P40") if change == "input" else HEADER
    changed = (header + bad).encode()
    assert changed != CAPTURE
    with pytest.raises(ConfigError):
        verify(changed, peer.edge.encode(simulated_report(changed)))


@pytest.mark.parametrize(
    "change",
    [
        "binding",
        "address",
        "same-public",
        "port-type",
        "missing",
        "sequence",
        "wrong-hash",
        "incomplete",
        "arp",
        "other-boot",
        "extra",
        "schema",
    ],
)
def test_packet_replay_rejects_modified_evidence(change):
    report = simulated_report(CAPTURE)
    if change == "binding":
        report["bindings"].pop()
    if change == "address":
        report["bindings"][2][1] = "198.51.100.41"
    if change == "same-public":
        report["bindings"][1][2] = report["bindings"][0][2]
    if change == "port-type":
        report["bindings"][0][2] = True
    if change == "missing":
        report["observed"].pop()
    if change == "sequence":
        report["observed"][4:8] = reversed(report["observed"][4:8])
    if change == "wrong-hash":
        report["observed"][7][2] = report["observed"][8][2]
    if change == "incomplete":
        report["complete"] = False
    if change == "arp":
        report["arp_confirmed"].pop()
    if change == "other-boot":
        report["readback_sha256"] = hashlib.sha256(b"other input").hexdigest()
    if change == "extra":
        report["unexpected"] = "extra"
    if change == "schema":
        report["schema"] = peer.trunk.SCHEMA
    with pytest.raises(ValueError):
        peer.replay(peer.edge.encode(report), CAPTURE)


def test_only_equivalent_pool_spelling_in_returned_lines_is_allowed():
    body = BODY.replace("netmask 255.255.255.0", "prefix-length 24")
    cap = (HEADER + body).encode()
    assert verify(cap, peer.edge.encode(simulated_report(cap))) == body
    with pytest.raises(ValueError):
        verify(cap, peer.edge.encode(simulated_report(CAPTURE)))
    for wrong in (
        cap.replace(b"prefix-length 24", b"prefix-length 25", 1),
        cap.replace(b"netmask 255.255.255.0", b"prefix-length 24", 1),
    ):
        with pytest.raises(ConfigError):
            verify(wrong, peer.edge.encode(simulated_report(wrong)))


def test_four_customer_trial_replays_with_original_readback_and_assignments():
    folder = BASE / "fixtures/captures/iosxe/c8000v-vrf-tcp/trial-1"
    cap = (folder / "filtered.txt").read_bytes()
    observations = (folder / "vrf-tcp.json").read_bytes()
    meta = json.loads((folder / "provenance.json").read_text())
    assert meta["result"] == "matched" and meta["removed"] and meta["runner_exit"] == 0
    assert meta["mode"] == "vrf-tcp" and meta["lan_ctrl_vlan"] == "off"
    assert (
        meta["runner_sha256"][meta["candidate"]] == hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    )
    assert meta["filtered_sha256"] == hashlib.sha256(cap).hexdigest()
    assert meta["observations_sha256"] == hashlib.sha256(observations).hexdigest()
    returned = verify(cap, observations)
    assert returned == (folder / "running-readback.cfg").read_text()
    assert len(returned.splitlines()) == meta["selected_lines"] == 53
    report = peer.replay(observations, cap)
    assert report["bindings"] == [
        [10, "198.51.100.1", 5062],
        [20, "198.51.100.1", 5063],
        [30, "198.51.100.31", 45000],
        [40, "198.51.100.41", 45000],
    ]
    assert len(report["observed"]) == 36
    for step in ("syn-ack", "response", "fin-ack"):
        assert [v for v, phase, _ in report["observed"] if phase == step] == [40, 30, 20, 10]
