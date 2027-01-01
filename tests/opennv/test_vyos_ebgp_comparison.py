"""Replay eBGP policy, route and peer observations without starting a VM."""

import hashlib
import json
import socket
from pathlib import Path

import pytest

from lab.eos.ipv6 import peer_worker as v6
from lab.eos.peer import peer_worker as v4
from lab.vyos.bgp_limits import (
    peer,
    policy_bundle,
    policy_peer,
    policy_probe,
    policy_report,
    report,
)
from lab.vyos.bgp_transit.peer import INBOUND
from opennv_rosetta import parse
from opennv_rosetta.bgp_filter_check import check_filters
from opennv_rosetta.device_check import check_device
from opennv_rosetta.openconfig import _ordered

CAPTURES = Path(__file__).resolve().parents[2] / "fixtures/captures/vyos/bgp-limits"


def evidence(folder):
    data = json.loads((folder / "provenance.json").read_text())
    for name, digest in data["artifacts"].items():
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest
    lines = (folder / "progress.txt").read_text()
    assert lines.splitlines()[0] == "start " + data["guest_sha256"]
    return lines


def test_interrupted_diagnostic_preserves_last_session_counters():
    folder = CAPTURES / "policy-first"
    lines = evidence(folder).splitlines()
    original = (CAPTURES / "trial-1/readback.set").read_text()
    assert (folder / "default.set").read_text() == original
    assert lines[7].startswith("read default ")
    assert (
        report.decode_readback(
            iter([lines[7].replace("read default ", "read initial ")]),
            policy_probe.phases()["default"],
        )
        == original
    )
    assert lines[8:] == [
        "step backend default 0 1 1 1",
        "step peer-before",
        "counts before 4 1 0 0 0 0 0 0",
        "counts before 6 1 0 0 0 0 0 0",
        "state before 0000 absent absent absent absent 0000 absent absent absent absent",
        "step peer-at-limit",
        "counts at-limit 4 0 1 0 0 0 0 0",
        "counts at-limit 6 0 1 0 0 0 0 0",
        "state at-limit 0000 absent absent absent absent 0000 absent absent absent absent",
        "fail internal",
    ]


@pytest.mark.parametrize("version", [4, 6])
def test_old_peer_ends_on_returned_prefix_while_monitor_records_it(version):
    def packet(prefix):
        if version == 4:
            return v4.make_update(prefix, asn=v4.REMOTE_AS, next_hop=v4.EOS_IP)
        return v6.ipv6_update((prefix,), next_hop=v6.EOS_IP)

    message = packet(INBOUND[version][0])
    left, right = socket.socketpair()
    with left, right:
        left.settimeout(1)
        right.settimeout(1)
        left.sendall(message)
        with pytest.raises(peer.Failure, match="session-message"):
            peer._receive_active(version, right)
        left.sendall(message)
        assert policy_peer.classify(version, *v4.recv_message(right)) == "returned"
    assert policy_peer.classify(version, 2, packet(INBOUND[version][1])[19:]) == "other"
    assert policy_peer.classify(version, 2, b"\x00" * 4) == "empty"
    assert policy_peer.classify(version, 2, b"\x00") == "unparsed"
    assert policy_peer.classify(version, 3, b"\x06\x01") == "notification-6-1"
    assert policy_peer.classify(version, 4, b"") == "keepalive"


def test_early_timeout_and_partial_trial_cannot_pass_as_completed_runs():
    first = evidence(CAPTURES / "policy-boot")
    assert len(first.splitlines()) == 1
    for progress in (first, evidence(CAPTURES / "policy")):
        for attempt in ("full", "dual"):
            with pytest.raises(ValueError):
                policy_report.replay(progress, attempt=attempt)


@pytest.mark.parametrize(
    "name,attempt,phases",
    [
        ("policy", "timeout", ["default", "required", "import4"]),
        ("policy-dual", "dual", ["import46"]),
    ],
)
def test_guest_replay_preserves_each_committed_filter_and_each_table(name, attempt, phases):
    folder = CAPTURES / name
    policy_bundle.verify()
    progress = evidence(folder)
    records, saved = policy_report.replay(progress, attempt=attempt)
    assert records == json.loads((folder / "observations.json").read_text())
    assert list(saved) == phases
    if "default" in saved:
        assert saved["default"] == (CAPTURES / "trial-1/readback.set").read_text()
    for phase, native in saved.items():
        rows = policy_probe.phases()[phase]
        assert native == (folder / (phase + ".set")).read_text()
        # Compare definitions by name, independent of the order of route maps in readback.
        assert _ordered(parse("vyos", native)) == _ordered(parse("vyos", "\n".join(rows) + "\n"))
        report = check_device("vyos", native)
        assert report.candidate.round_trip and not report.candidate.unresolved
        for version in (4, 6):
            family = f"ipv{version}"
            permitted = phase in {"default", "import46"} or (phase == "import4" and version == 4)
            for stage in ("at-limit", "repeat"):
                row = records[phase][stage][family]
                assert row["accepted_prefixes"] == int(permitted)
                assert row["kernel"] == ("peer" if permitted else "absent")
                assert row["bgp"] == ("1000" if permitted else "0000")
            if phase != "default":
                route = {
                    "neighbor": policy_probe.PEERS[version],
                    "direction": "import",
                    "prefix": INBOUND[version][0],
                    "expect": "permit" if permitted else "deny",
                }
                decision = check_filters("vyos", parse("vyos", native), [route])
                assert decision["passed"]
                assert ("reason" in decision["routes"][0]) == (not permitted)


@pytest.mark.parametrize(
    "before,after",
    [
        ("step backend default 0 1 1 1", "step backend default 0 1 0 1"),
        ("counts at-limit 4 1 1 1", "counts at-limit 4 1 0 1"),
        ("counts at-limit 6 1 1 1", "counts at-limit 6 0 1 1"),
        ("counts repeat 4 1 4 0 1 1", "counts repeat 4 1 4 0 0 1"),
        ("step replies-4-returned,empty", "step replies-4-empty"),
        ("step replies-6-returned,empty", "step replies-6-unparsed"),
        ("state repeat 1000 peer", "state repeat 1000 absent"),
        ("read required 2-16", "read required 1-16"),
        ("step disconnected import4\n", ""),
        ("step phase import46\n", ""),
    ],
)
def test_policy_replay_rejects_loss_of_evidence(before, after):
    progress = (CAPTURES / "policy/progress.txt").read_text()
    assert before in progress
    with pytest.raises(ValueError):
        policy_report.replay(progress.replace(before, after, 1), attempt="timeout")
