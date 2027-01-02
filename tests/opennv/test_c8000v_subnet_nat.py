"""Check both directions and the four boundary controls of the subnet NAT lab."""

import hashlib
import json
import socket
import struct
from pathlib import Path

import pytest

from lab.c8000v import subnet_nat_peer as peer
from lab.c8000v.replay import INPUT, OUTPUT
from lab.c8000v.replay_subnet_nat import SOURCE, verify
from opennv_rosetta import ConfigError, check_nat_flows

BASE = Path(__file__).parents[2]
FLOWS = (BASE / "examples/iosxe-subnet-nat-flows.json").read_text()
LINES = SOURCE.read_text().splitlines()
BODY = "\n".join(row for row in LINES if row not in {"!", " no shutdown"}) + "\n"
HEADER = "\n".join(
    [
        INPUT,
        "configure terminal",
        LINES[0],
        "no logging console",
        *("exit" if row == "!" else row.strip() for row in LINES[1:]),
        "end",
        "terminal length 0",
        OUTPUT,
        "",
    ]
)


def test_runner_pins_the_exact_candidate():
    for filename in (
        "Dockerfile",
        "run-container.sh",
        "run.sh",
        "run-c8000v.exp",
        "run-c8000v-edge.exp",
    ):
        assert "subnet-nat" in (SOURCE.parent / filename).read_text()
    assert (
        hashlib.sha256(SOURCE.read_bytes()).hexdigest()
        in (SOURCE.parent / "run-container.sh").read_text()
    )


def header(data):
    return (
        {6: "tcp", 17: "udp"}[data[23]],
        socket.inet_ntoa(data[26:30]),
        socket.inet_ntoa(data[30:34]),
        *struct.unpack("!HH", data[34:38]),
    )


def test_saved_flow_expectations_match_injected_and_expected_frames():
    probes = list(peer.probes())
    assert len(probes) == 24
    for case in json.loads(FLOWS):
        fields = ("protocol", "source", "destination", "source-port", "destination-port")
        before = tuple(case[key] for key in fields)
        candidates = [
            p
            for p in probes
            if p.flow.flags in {0, peer.edge.SYN} and header(p.frame(False)) == before
        ]
        (probe,) = candidates
        inbound = case["direction"] == "inbound"
        assert probe.flow.ingress == (peer.WAN if inbound else peer.LAN)
        if inbound and case["expected"]["kind"] == "no-match":
            assert probe.result() == "no-delivery"
            continue
        after = list(before)
        if case["expected"]["kind"] == "static":
            after[2 if inbound else 1] = case["expected"]["address"]
        assert tuple(after) == header(probe.frame(True))
        assert probe.result() != "no-delivery"


@pytest.mark.parametrize(
    "fault", [None, "late", "control", "wrong-address", "wrong-side", "missing", "bad-checksum"]
)
def test_live_comparison_requires_each_delivery_and_both_silent_controls(monkeypatch, fault):
    links = [object(), object()]
    sent = []
    remaining = iter(peer.probes())

    def receive(links, seconds, confirmed):
        if not confirmed:
            confirmed.update(peer.MACS)
            return
        probe = next(remaining, None)
        if probe is None:
            if fault == "late":
                yield peer.WAN, next(peer.probes()).frame(True)
            return
        assert sent[-1] == (links[probe.flow.ingress], probe.frame(False))
        if probe.public in peer.UNPUBLISHED:
            assert seconds == peer.SILENCE
            if fault == "control":
                yield peer.LAN, next(peer.probes()).frame(True)
            return
        if fault == "missing":
            return
        side = 1 - probe.flow.ingress
        data = probe.frame(True)
        if fault == "wrong-address":
            data = probe._replace(public="203.0.113.130").frame(True)
        if fault == "wrong-side":
            side = 1 - side
        if fault == "bad-checksum":
            data = data[:24] + bytes([data[24] ^ 1]) + data[25:]
        yield side, data

    monkeypatch.setattr(peer, "send", lambda link, data: sent.append((link, data)))
    monkeypatch.setattr(peer, "receive", receive)
    capture = (HEADER + BODY).encode()
    report = peer.initial(capture)
    if fault:
        with pytest.raises(ValueError):
            peer.exercise(links, report)
        assert not report["complete"]
        return
    peer.exercise(links, report)
    assert report["complete"]
    assert verify(capture, peer.edge.encode(report)) == BODY
    assert check_nat_flows("iosxe", BODY, FLOWS)["passed_known_checks"]


def sample(capture):
    report = peer.initial(capture)
    report.update(
        complete=True,
        observed=[[p.flow.name, p.result()] for p in peer.probes()],
        arp_confirmed=sorted(peer.MACS),
    )
    return report


@pytest.mark.parametrize(
    "fault", ["different-boot-data", "missing", "reversed", "host", "partial", "extra"]
)
def test_replay_rejects_modified_evidence(fault):
    capture = (HEADER + BODY).encode()
    report = sample(capture)
    if fault == "different-boot-data":
        report["readback_sha256"] = "0" * 64
    if fault == "missing":
        report["observed"].pop()
    if fault == "reversed":
        report["observed"].reverse()
    if fault == "host":
        report["arp_confirmed"].pop()
    if fault == "partial":
        report["complete"] = False
    if fault == "extra":
        report["unexpected"] = 1
    with pytest.raises(ValueError):
        verify(capture, peer.edge.encode(report))


@pytest.mark.parametrize(
    "body",
    [
        BODY.replace("/26", "/25"),
        BODY.replace("203.0.113.128", "203.0.113.64"),
        BODY.replace(" no snmp trap link-status\n", ""),
        BODY.replace(" no logging event link-status\n", "").replace(
            " no snmp trap link-status\n",
            " no snmp trap link-status\n no logging event link-status\n",
        ),
    ],
)
def test_rebinding_report_does_not_hide_changed_config(body):
    capture = (HEADER + body).encode()
    with pytest.raises(ConfigError):
        verify(capture, peer.edge.encode(sample(capture)))


def test_saved_subnet_trial_links_returned_settings_to_packets_and_expected_decisions():
    trial = BASE / "fixtures/captures/iosxe/c8000v-subnet-nat/trial-1"
    meta = json.loads((trial / "provenance.json").read_text())
    capture = (trial / "filtered.txt").read_bytes()
    traffic = (trial / "subnet-nat.json").read_bytes()
    assert meta["resources"]["network"] == "none" and not meta["resources"]["host_mounts"]
    assert meta["removed"] and meta["runner_exit"] == 0 and meta["result"] == "matched"
    assert (
        meta["runner_sha256"][meta["candidate"]] == hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    )
    assert meta["filtered_sha256"] == hashlib.sha256(capture).hexdigest()
    assert meta["observations_sha256"] == hashlib.sha256(traffic).hexdigest()
    returned = verify(capture, traffic)
    assert returned == (trial / "running-readback.cfg").read_text()
    assert len(returned.splitlines()) == meta["selected_lines"] == 10
    report = check_nat_flows("iosxe", returned, FLOWS)
    assert report["passed_known_checks"] and len(report["results"]) == meta["offline_cases"] == 10
    assert report == check_nat_flows("iosxe", SOURCE.read_text(), FLOWS)
    observed = dict(json.loads(traffic)["observed"])
    assert {key for key, result in observed.items() if result == "no-delivery"} == {
        "control-203.0.113.127",
        "control-203.0.113.192",
    }
    assert len(observed) - 2 == meta["routed_datagrams"] == 22
    assert sum(bool(p.flow.flags) for p in peer.probes()) == meta["tcp_segments"] == 12
    assert meta["udp_datagrams"] == 10 and meta["untranslated_outbound"] == 2
    assert {"plain-192.0.2.63", "plain-192.0.2.128"} <= observed.keys()
    assert meta["startup_persistence_tested"] is False


def test_candidate_is_part_of_the_automated_research_inventory():
    rows = json.loads((BASE / "fixtures/research/iosxe.json").read_text())
    case = next(row for row in rows if row["id"] == "iosxe-nat44-subnet-ethernet")
    assert case["native"] == SOURCE.read_text()
